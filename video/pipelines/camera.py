"""One camera's live pipeline: capture → detect and track → draw → JPEG, each stage timed.

Two threads per camera:
- the capture thread reads frames as fast as the source delivers them and keeps only the newest one, so a
  slow model never builds up a backlog (latency stays one frame, frames are dropped instead);
- the processing thread takes the newest frame, runs detection and tracking, draws, and encodes it.

Every number reported by ``stats()`` is measured on this machine while it runs.
"""

from __future__ import annotations

import logging
import threading
import time
from collections import Counter, deque
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum
from statistics import fmean
from typing import Any, Protocol

from cv.analytics.zones import ZoneAnalyzer
from cv.detection.types import Detection
from cv.detection.yolo import Detector
from cv.tracking.history import TrackHistory
from video.sources.base import Frame, SourceKind, SourceSpec, VideoSource

log = logging.getLogger("aerovision.camera")


def _cv2() -> Any:
    """OpenCV is imported on first use so the API starts without the cv extra (it then reports cameras
    as unavailable instead of failing to boot)."""
    import cv2  # noqa: PLC0415

    return cv2


class ReidSink(Protocol):
    """Where person detections go for cross-camera Re-ID (``cv.reid.service.ReidService``)."""

    def submit(self, camera_id: str, frame: Frame, detections: list[Detection], now: float) -> None: ...

    def labels(self, camera_id: str) -> dict[int, str]: ...

    def forget_camera(self, camera_id: str) -> None: ...


class FloorSink(Protocol):
    """Where calibrated cameras send people for floor positions (``cv.spatial.floor.FloorMap``)."""

    def update(
        self,
        camera_id: str,
        detections: list[Detection],
        size: tuple[int, int],
        labels: dict[int, str],
        now: float,
    ) -> None: ...


class CameraState(StrEnum):
    STARTING = "starting"  # loading the model / first connection attempt
    LIVE = "live"
    RECONNECTING = "reconnecting"  # the source failed; retrying with back-off
    STOPPED = "stopped"


@dataclass
class _Rolling:
    """Rolling window of recent measurements."""

    size: int = 60
    values: deque[float] = field(default_factory=deque)

    def add(self, value: float) -> None:
        self.values.append(value)
        while len(self.values) > self.size:
            self.values.popleft()

    def mean(self) -> float | None:
        return round(fmean(self.values), 2) if self.values else None


class _Rate:
    """Events per second over the last few seconds."""

    def __init__(self, window_seconds: float = 3.0) -> None:
        self._window = window_seconds
        self._stamps: deque[float] = deque()

    def tick(self, now: float) -> None:
        self._stamps.append(now)
        self._trim(now)

    def per_second(self, now: float) -> float | None:
        self._trim(now)
        if len(self._stamps) < 2:  # noqa: PLR2004
            return None
        span = max(now - self._stamps[0], 1e-6)
        return round((len(self._stamps) - 1) / span, 1)

    def _trim(self, now: float) -> None:
        while self._stamps and now - self._stamps[0] > self._window:
            self._stamps.popleft()


@dataclass(frozen=True)
class TrackView:
    track_id: int
    label: str
    confidence: float
    age_seconds: float
    global_id: str | None = None  # cross-camera identity from Re-ID, people only


@dataclass(frozen=True)
class CameraStats:
    state: CameraState
    last_error: str | None
    device: str | None
    resolution: tuple[int, int] | None  # width, height of the processed frames
    capture_fps: float | None
    processed_fps: float | None
    dropped_frames: int
    stage_ms: dict[str, float | None]
    counts: dict[str, int]  # objects in the current frame, by class
    active_tracks: list[TrackView]
    unique_track_ids: int
    frames_processed: int
    last_frame_at: float | None  # wall-clock capture time (Unix seconds) of the newest processed frame
    uptime_seconds: float | None


class CameraPipeline:
    def __init__(
        self,
        camera_id: str,
        spec: SourceSpec,
        source_factory: Callable[[SourceSpec], VideoSource],
        detector_factory: Callable[[], Detector],
        max_width: int = 1280,
        jpeg_quality: int = 80,
        max_backoff_seconds: float = 10.0,
        zones: ZoneAnalyzer | None = None,
        reid: ReidSink | None = None,
        floor: FloorSink | None = None,
        privacy: Callable[[], bool] | None = None,
        mirror: Callable[[], bool] | None = None,
    ) -> None:
        self._mirror = mirror  # returns True when frames are flipped left-right as they arrive
        self._privacy = privacy  # returns True when heads must be pixelated in the shown video
        self._floor = floor
        self.zones = zones or ZoneAnalyzer()
        self._reid = reid
        self.camera_id = camera_id
        self.spec = spec
        self._source_factory = source_factory
        self._detector_factory = detector_factory
        self._max_width = max_width
        self._jpeg_quality = jpeg_quality
        self._max_backoff = max_backoff_seconds

        self._stop = threading.Event()
        self._new_frame = threading.Condition()
        self._lock = threading.Lock()
        self._threads: list[threading.Thread] = []
        self._stopping: list[threading.Thread] = []
        self._source: VideoSource | None = None

        self._frame: Frame | None = None
        self._frame_at = (0.0, 0.0)  # (monotonic, wall clock) when the waiting frame was captured
        self._last_frame_at: float | None = None
        self._frame_seq = 0
        self._jpeg: bytes | None = None
        self._clean: Any = None  # the shown frame before boxes are drawn (faces masked when that is on)
        self._jpeg_seq = 0
        self._reconnected = False

        self._state = CameraState.STOPPED
        self._error: str | None = None
        self._device: str | None = None
        self._resolution: tuple[int, int] | None = None
        self._started_at: float | None = None
        self._capture_rate, self._process_rate = _Rate(), _Rate()
        self._stages: dict[str, _Rolling] = {}
        self._dropped = 0
        self._processed = 0
        self._detections: list[Detection] = []
        self._history = TrackHistory()

    # ── lifecycle ────────────────────────────────────────────────────────────────────────────────────
    def start(self) -> None:
        if self._threads:
            return
        self._stop.clear()
        with self._lock:  # a restarted camera starts from zero, not from its previous run's numbers
            self._capture_rate, self._process_rate = _Rate(), _Rate()
            self._stages, self._dropped, self._processed = {}, 0, 0
            self._detections, self._jpeg, self._resolution = [], None, None
            self._last_frame_at = None
            self._history.clear()
        with self._new_frame:
            self._frame = None
        self._set_state(CameraState.STARTING)
        self._started_at = time.monotonic()
        self._threads = [
            threading.Thread(target=self._capture_loop, name=f"capture-{self.camera_id}", daemon=True),
            threading.Thread(target=self._process_loop, name=f"process-{self.camera_id}", daemon=True),
        ]
        for t in self._threads:
            t.start()

    def stop(self, wait: bool = True, timeout: float = 5.0) -> None:
        """Asks both threads to finish. The capture thread closes its own source: releasing a camera from
        another thread while it is inside ``read()`` can freeze AVFoundation and FFmpeg.

        ``wait=False`` returns at once (used by the API, so switching a camera off never blocks a request);
        the threads end within one frame, or within the stream read timeout for an unresponsive phone."""
        self._stop.set()
        with self._new_frame:
            self._new_frame.notify_all()
        threads, self._threads = self._threads, []
        self._set_state(CameraState.STOPPED)
        self._started_at = None
        if wait:
            self.join(threads, timeout)
        else:
            self._stopping = threads

    def join(self, threads: list[threading.Thread] | None = None, timeout: float = 5.0) -> bool:
        """Waits for the threads of a stopped pipeline. True when they have all finished."""
        deadline = time.monotonic() + timeout
        for t in threads if threads is not None else self._stopping:
            t.join(max(0.0, deadline - time.monotonic()))
        return not any(t.is_alive() for t in (threads if threads is not None else self._stopping))

    @property
    def running(self) -> bool:
        return bool(self._threads)

    # ── outputs ──────────────────────────────────────────────────────────────────────────────────────
    def latest_jpeg(self) -> tuple[int, bytes | None]:
        with self._lock:
            return self._jpeg_seq, self._jpeg

    @property
    def device(self) -> str | None:
        """Where the detector runs ("mps", "cuda", "cpu"); None before it has started."""
        return self._device

    def clean_jpeg(self) -> bytes | None:
        """The latest frame as shown, without boxes or zones (3D scan); None before the first frame."""
        with self._lock:
            frame = self._clean
        if frame is None:
            return None
        import cv2  # noqa: PLC0415

        ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 90])
        return buf.tobytes() if ok else None

    def stats(self) -> CameraStats:
        now = time.monotonic()
        labels = self._reid.labels(self.camera_id) if self._reid is not None else {}
        with self._lock:
            counts = Counter(d.label for d in self._detections)
            tracks = [
                TrackView(t.track_id, t.label, t.confidence, round(t.age_seconds, 1), labels.get(t.track_id))
                for t in self._history.active(now)
            ]
            return CameraStats(
                state=self._state,
                last_error=self._error,
                device=self._device,
                resolution=self._resolution,
                capture_fps=self._capture_rate.per_second(now),
                processed_fps=self._process_rate.per_second(now),
                dropped_frames=self._dropped,
                stage_ms={name: r.mean() for name, r in self._stages.items()},
                counts=dict(counts),
                active_tracks=tracks,
                unique_track_ids=self._history.unique_count,
                frames_processed=self._processed,
                uptime_seconds=round(now - self._started_at, 1) if self._started_at else None,
                last_frame_at=self._last_frame_at,
            )

    # ── threads ──────────────────────────────────────────────────────────────────────────────────────
    def _capture_loop(self) -> None:
        backoff = 1.0
        while not self._stop.is_set():
            source = self._source_factory(self.spec)
            try:
                source.open()
            except Exception as exc:  # any driver error: report it and retry, never end the thread
                self._fail(str(exc) or type(exc).__name__)
                self._stop.wait(backoff)
                backoff = min(backoff * 2, self._max_backoff)
                continue
            self._source = source
            backoff = 1.0
            read_error: str | None = None
            while not self._stop.is_set():
                try:
                    frame = source.read()
                except Exception as exc:  # a driver that raises instead of returning None
                    read_error = f"{type(exc).__name__}: {exc}"
                    frame = None
                if frame is None:
                    break
                frame = self._fit(frame)
                if self._mirror is not None and self._mirror():
                    frame = frame[:, ::-1].copy()  # before everything else: detection, zones, Re-ID all agree
                now = time.monotonic()
                with self._new_frame:
                    if self._frame is not None:
                        self._dropped += 1  # the previous frame was never processed
                    self._frame = frame
                    self._frame_at = (now, time.time())
                    self._frame_seq += 1
                    self._new_frame.notify()
                with self._lock:  # read() mostly waits for the camera, so its duration is not a cost
                    self._capture_rate.tick(now)
            source.close()  # always on this thread, after read() has returned
            self._source = None
            if not self._stop.is_set():
                self._fail(
                    read_error
                    or (
                        "The video file ended or could not be decoded"
                        if self.spec.kind is SourceKind.FILE
                        else "The stream stopped sending frames"
                    )
                )
                self._reconnected = True
                self._stop.wait(backoff)
                backoff = min(backoff * 2, self._max_backoff)

    def _process_loop(self) -> None:
        try:
            detector = self._detector_factory()
        except Exception as exc:
            log.exception("model failed to load", extra={"camera": self.camera_id})
            self._fail(f"Model failed to load: {exc}")
            return
        with self._lock:
            self._device = detector.device
        last_seq = 0

        def ready() -> bool:
            return self._frame_seq != last_seq or self._stop.is_set()

        while not self._stop.is_set():
            with self._new_frame:
                self._new_frame.wait_for(ready, 1.0)
                if self._stop.is_set() or self._frame is None or self._frame_seq == last_seq:
                    continue
                frame, last_seq, self._frame = self._frame, self._frame_seq, None
                captured = self._frame_at
            if self._reconnected:
                detector.reset()
                if self._reid is not None:
                    self._reid.forget_camera(self.camera_id)
                with self._lock:
                    self._history.clear()
                self._reconnected = False
            self._process(frame, detector, captured)

    def _process(self, frame: Frame, detector: Detector, captured: tuple[float, float]) -> None:
        from cv.common.draw import annotate, draw_zones  # noqa: PLC0415  needs OpenCV

        cv2 = _cv2()
        detections, times = detector.detect(frame)
        now = time.monotonic()
        with self._lock:
            self._history.update(detections, now)
            trails = self._history.trails()
        size = (frame.shape[1], frame.shape[0])
        self.zones.update(detections, size, now)
        labels: dict[int, str] = {}
        if self._reid is not None:
            self._reid.submit(self.camera_id, frame, detections, now)
            labels = self._reid.labels(self.camera_id)
        if self._floor is not None:
            self._floor.update(self.camera_id, detections, size, labels, now)
        t0 = time.perf_counter()
        shown = frame
        if self._privacy is not None and self._privacy():
            from cv.common.privacy import HEADS, blur_heads  # noqa: PLC0415

            people = any(d.label == "person" for d in detections)
            heads = HEADS.heads(frame, detector.device) if people else []
            shown = blur_heads(frame.copy(), detections, heads)
        drawn = draw_zones(annotate(shown, detections, trails, labels), self.zones.overlay())
        t1 = time.perf_counter()
        ok, buf = cv2.imencode(".jpg", drawn, [cv2.IMWRITE_JPEG_QUALITY, self._jpeg_quality])
        t2 = time.perf_counter()
        if not ok:
            return
        with self._lock:
            self._jpeg, self._jpeg_seq = buf.tobytes(), self._jpeg_seq + 1
            self._clean = shown
            self._detections = detections
            self._resolution = (frame.shape[1], frame.shape[0])
            self._processed += 1
            self._process_rate.tick(now)
            self._record("preprocess", times.preprocess)
            self._record("inference", times.inference)
            self._record("postprocess", times.postprocess)
            for name, value in times.extras.items():
                self._record(name, value)
            self._record("draw", (t1 - t0) * 1000)
            self._record("encode", (t2 - t1) * 1000)
            # capture → annotated frame ready: includes waiting for the model, the real delay a viewer sees
            self._record("end_to_end", (time.monotonic() - captured[0]) * 1000)
            self._last_frame_at = captured[1]
            if self._state is not CameraState.LIVE and not self._stop.is_set():  # a stop wins any race
                self._state, self._error = CameraState.LIVE, None
                log.info("camera live", extra={"camera": self.camera_id})

    def reset_tracks(self) -> None:
        """Start tracking over on the next frame (the image changed geometry, e.g. mirrored)."""
        self._reconnected = True

    # ── helpers ──────────────────────────────────────────────────────────────────────────────────────
    def _fit(self, frame: Frame) -> Frame:
        h, w = frame.shape[:2]
        if w <= self._max_width:
            return frame
        scale = self._max_width / w
        cv2 = _cv2()
        resized: Frame = cv2.resize(frame, (self._max_width, round(h * scale)), interpolation=cv2.INTER_AREA)
        return resized

    def _record(self, stage: str, ms: float) -> None:  # caller holds self._lock
        self._stages.setdefault(stage, _Rolling()).add(ms)

    def _fail(self, message: str) -> None:
        if self._stop.is_set():
            return
        with self._lock:
            changed = message != self._error
            self._state, self._error = CameraState.RECONNECTING, message
        if changed:
            log.warning("camera unavailable", extra={"camera": self.camera_id, "reason": message})

    def _set_state(self, state: CameraState) -> None:
        with self._lock:
            self._state = state
            if state is CameraState.STOPPED:
                self._error = None
