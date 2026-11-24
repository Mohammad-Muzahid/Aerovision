"""Ultralytics YOLO detection with ByteTrack tracking.

One ``YoloTracker`` per camera: the tracker keeps per-camera state (track IDs, motion), so cameras must
not share an instance. The weights are loaded once per instance (YOLO26n is about 5 MB).

Licence: Ultralytics YOLO is AGPL-3.0, which is why this project is AGPL-3.0 too.
"""

from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Any, Protocol

from cv.detection.types import AIRPORT_CLASSES, Detection, StageTimes
from video.sources.base import Frame

# PyTorch's MPS backend is not safe to drive from several threads at once, so inference from all cameras
# is serialised through this lock. Cameras still run in parallel for capture, drawing and encoding.
_INFERENCE_LOCK = threading.Lock()


class Detector(Protocol):
    """Anything that turns a frame into tracked detections. Tests use a fake implementation."""

    @property
    def device(self) -> str: ...

    def detect(self, frame: Frame) -> tuple[list[Detection], StageTimes]: ...

    def reset(self) -> None: ...


class YoloTracker:
    def __init__(
        self,
        weights: str | Path,
        device: str,
        classes: dict[int, str] | None = None,
        confidence: float = 0.35,
        image_size: int = 640,
        tracker: str = "bytetrack.yaml",
    ) -> None:
        from ultralytics import YOLO  # type: ignore[attr-defined]  # noqa: PLC0415

        self._model: Any = YOLO(str(weights))
        self._device = device
        self._classes = classes or AIRPORT_CLASSES
        self._confidence = confidence
        self._image_size = image_size
        self._tracker = tracker

    @property
    def device(self) -> str:
        return self._device

    def detect(self, frame: Frame) -> tuple[list[Detection], StageTimes]:
        with _INFERENCE_LOCK:
            start = time.perf_counter()
            results = self._model.track(
                frame,
                persist=True,
                tracker=self._tracker,
                device=self._device,
                classes=list(self._classes),
                conf=self._confidence,
                imgsz=self._image_size,
                verbose=False,
            )
            total_ms = (time.perf_counter() - start) * 1000
        result = results[0]
        speed: dict[str, float] = result.speed or {}
        pre, inf, post = (float(speed.get(k) or 0.0) for k in ("preprocess", "inference", "postprocess"))
        times = StageTimes(
            preprocess=pre,
            inference=inf,
            postprocess=post,
            # the tracker update runs inside track(); its cost is whatever the YOLO stages do not account for
            extras={"tracking": max(0.0, total_ms - pre - inf - post), "detect_track_total": total_ms},
        )
        return self._to_detections(result), times

    def reset(self) -> None:
        """Forgets all tracks (used when a camera reconnects, so stale IDs are not carried over)."""
        predictor = getattr(self._model, "predictor", None)
        for tracker in getattr(predictor, "trackers", None) or []:
            tracker.reset()

    def _to_detections(self, result: Any) -> list[Detection]:
        boxes = result.boxes
        if boxes is None or len(boxes) == 0:
            return []
        xyxy = boxes.xyxy.cpu().tolist()
        cls = boxes.cls.int().cpu().tolist()
        conf = boxes.conf.cpu().tolist()
        ids = boxes.id.int().cpu().tolist() if boxes.id is not None else [None] * len(xyxy)
        return [
            Detection(
                class_id=c,
                label=self._classes.get(c, str(c)),
                confidence=round(p, 3),
                box=(b[0], b[1], b[2], b[3]),
                track_id=t,
            )
            for b, c, p, t in zip(xyxy, cls, conf, ids, strict=True)
        ]
