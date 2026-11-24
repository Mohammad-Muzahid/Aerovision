"""Runs Re-ID beside the camera pipelines without slowing them down.

Each pipeline hands over its person detections after every frame (``submit``). The service picks a few good
crops per track (at most one every ``sample_seconds``, tall enough, confident enough, not cut off by the image
edge), copies them, and queues them. One worker thread embeds the queue in batches and updates the
``IdentityRegistry``. When the queue is full new crops are dropped, never the video.
"""

from __future__ import annotations

import logging
import queue
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

import numpy as np

from cv.detection.types import Detection
from cv.reid.registry import IdentityRegistry
from video.sources.base import Frame

log = logging.getLogger("aerovision.reid")

MIN_CROP_HEIGHT = 64  # pixels; smaller crops carry too little appearance to match on
MIN_CONFIDENCE = 0.5
EDGE_MARGIN = 4  # pixels; boxes touching the image edge show only part of a person
BATCH = 16


class Embedder(Protocol):
    @property
    def device(self) -> str: ...

    def embed(self, crops: list[Frame]) -> np.ndarray: ...


@dataclass(frozen=True)
class _Job:
    camera_id: str
    track_ids: list[int]
    crops: list[Frame]
    at: float


@dataclass(frozen=True)
class ReidStatus:
    enabled: bool
    state: str  # "off", "loading", "running", "failed"
    error: str | None
    device: str | None
    embedded: int
    dropped: int
    embed_ms: float | None


class ReidService:
    def __init__(
        self,
        embedder_factory: Callable[[], Embedder],
        registry: IdentityRegistry,
        sample_seconds: float = 0.5,
        queue_size: int = 64,
    ) -> None:
        self.registry = registry
        self._factory = embedder_factory
        self._sample_seconds = sample_seconds
        self._queue: queue.Queue[_Job] = queue.Queue(maxsize=queue_size)
        self._last_sample: dict[tuple[str, int], float] = {}
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self._state: str = "off"
        self._error: str | None = None
        self._device: str | None = None
        self._embedded = self._dropped = 0
        self._embed_ms: float | None = None

    # ── lifecycle ────────────────────────────────────────────────────────────────────────────────────
    def start(self) -> None:
        if self._thread is not None:
            return
        self._stop.clear()
        self._state = "loading"
        self._thread = threading.Thread(target=self._run, name="reid", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout)
            self._thread = None
        self._state = "off"

    # ── called by pipelines ──────────────────────────────────────────────────────────────────────────
    def submit(self, camera_id: str, frame: Frame, detections: list[Detection], now: float) -> None:
        people = [d for d in detections if d.label == "person" and d.track_id is not None]
        self.registry.seen(camera_id, [d.track_id for d in people if d.track_id is not None], time.time())
        if self._state != "running":
            return
        h, w = frame.shape[:2]
        ids: list[int] = []
        crops: list[Frame] = []
        for d in people:
            assert d.track_id is not None  # noqa: S101  filtered above
            key = (camera_id, d.track_id)
            if now - self._last_sample.get(key, -1e9) < self._sample_seconds:
                continue
            x1, y1, x2, y2 = (int(v) for v in d.box)
            if d.confidence < MIN_CONFIDENCE or y2 - y1 < MIN_CROP_HEIGHT:
                continue
            if x1 < EDGE_MARGIN or y1 < EDGE_MARGIN or x2 > w - EDGE_MARGIN or y2 > h - EDGE_MARGIN:
                continue
            self._last_sample[key] = now
            ids.append(d.track_id)
            crops.append(frame[max(0, y1) : y2, max(0, x1) : x2].copy())
        if len(self._last_sample) > 5000:  # noqa: PLR2004  prune tracks long gone
            self._last_sample = {k: t for k, t in self._last_sample.items() if now - t < 60}  # noqa: PLR2004
        if not crops:
            return
        try:
            self._queue.put_nowait(_Job(camera_id, ids, crops, time.time()))
        except queue.Full:
            with self._lock:
                self._dropped += len(crops)

    def labels(self, camera_id: str) -> dict[int, str]:
        return self.registry.labels(camera_id)

    def forget_camera(self, camera_id: str) -> None:
        self.registry.forget_camera(camera_id)
        for key in [k for k in self._last_sample if k[0] == camera_id]:
            self._last_sample.pop(key, None)

    def status(self, enabled: bool = True) -> ReidStatus:
        with self._lock:
            return ReidStatus(
                enabled, self._state, self._error, self._device, self._embedded, self._dropped, self._embed_ms
            )

    # ── worker ───────────────────────────────────────────────────────────────────────────────────────
    def _run(self) -> None:
        try:
            embedder = self._factory()
        except Exception as exc:
            log.exception("re-id model failed to load")
            with self._lock:
                self._state, self._error = "failed", f"Re-ID model failed to load: {exc}"
            return
        with self._lock:
            self._state, self._device = "running", embedder.device
        while not self._stop.is_set():
            try:
                jobs = [self._queue.get(timeout=0.5)]
            except queue.Empty:
                continue
            while len(jobs) < BATCH:
                try:
                    jobs.append(self._queue.get_nowait())
                except queue.Empty:
                    break
            crops = [c for j in jobs for c in j.crops]
            t0 = time.perf_counter()
            try:
                vectors = embedder.embed(crops)
            except Exception:
                log.exception("re-id embedding failed")
                continue
            ms = (time.perf_counter() - t0) * 1000
            i = 0
            for job in jobs:
                for tid in job.track_ids:
                    self.registry.observe(job.camera_id, tid, vectors[i], job.at)
                    i += 1
            with self._lock:
                self._embedded += len(crops)
                self._embed_ms = ms if self._embed_ms is None else 0.9 * self._embed_ms + 0.1 * ms
