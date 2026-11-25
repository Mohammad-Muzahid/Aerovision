"""Privacy masking on the video the dashboard shows (Phase 9).

Heads are pixelated before boxes are drawn, so faces are not visible in the live view or in stills sent to the
VLM. Detection, tracking and Re-ID run on the original frame (Re-ID uses clothing appearance, which stays
visible); nothing is recorded either way.

Where the head is: a small YOLO pose model finds face keypoints (nose, eyes, ears) and the head box is built
around them, so a close-up person, a seated person or a box that starts above the head is masked on the face,
not on the top of the box. A person box with no head found inside it (pose model missed, or the pose model
is not available) falls back to its top ``HEAD_FRACTION``: masking too much beats showing a face.
"""

from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Any

import numpy as np

from cv.detection.types import Detection
from inference.base.lock import INFERENCE_LOCK
from video.sources.base import Frame

log = logging.getLogger(__name__)

HEAD_FRACTION = 0.22  # fallback only
BLOCKS = 6  # pixel blocks across a head: unrecognisable, still shows that someone is there
POSE_WEIGHTS = Path("models/detection/yolo26n-pose.pt")
POSE_IMAGE_SIZE = 640
POSE_CONFIDENCE = 0.25
KEYPOINT_CONFIDENCE = 0.4
HEAD_KEYPOINTS = (0, 1, 2, 3, 4)  # COCO: nose, left eye, right eye, left ear, right ear
SHOULDERS = (5, 6)

Box = tuple[int, int, int, int]


def head_box(kps: np.ndarray, frame_size: tuple[int, int]) -> Box | None:
    """Head box from one person's 17 COCO keypoints (rows of x, y, confidence); None if no face point."""
    w, h = frame_size
    head = kps[list(HEAD_KEYPOINTS)]
    head = head[head[:, 2] >= KEYPOINT_CONFIDENCE]
    if not len(head):
        return None
    cx, cy = float(head[:, 0].mean()), float(head[:, 1].mean())
    ears = (kps[[3, 4], 2] >= KEYPOINT_CONFIDENCE).any()
    # ear to ear is about the head's width; eyes alone span about 40 % of it
    size = (1.3 if ears else 2.5) * float(np.ptp(head[:, 0])) if len(head) > 1 else 0.0
    shoulders = kps[list(SHOULDERS)]
    if (shoulders[:, 2] >= KEYPOINT_CONFIDENCE).all():
        size = max(size, 0.42 * abs(float(shoulders[0, 0] - shoulders[1, 0])))
    size = max(size, 0.04 * max(w, h), 12.0)  # one far-away face point: still a sensible box
    bw, bh = size, size * 1.35
    cy -= 0.1 * bh  # face points sit below the middle of the head (hair, forehead)
    x1, x2 = max(0, int(cx - bw / 2)), min(w, int(cx + bw / 2))
    y1, y2 = max(0, int(cy - bh / 2)), min(h, int(cy + bh / 2))
    return (x1, y1, x2, y2) if x2 - x1 >= 2 and y2 - y1 >= 2 else None  # noqa: PLR2004


class HeadLocator:
    """Shared pose model; loaded on first use, shares the accelerator lock with detection and Re-ID."""

    def __init__(self, weights: Path = POSE_WEIGHTS) -> None:
        self._weights = weights
        self._model: Any = None
        self._failed = False
        self._load_lock = threading.Lock()

    def heads(self, frame: Frame, device: str | None) -> list[Box] | None:
        """Head boxes in the frame, or None when the pose model is unavailable (caller falls back)."""
        model = self._load()
        if model is None:
            return None
        with INFERENCE_LOCK:
            result = model.predict(
                frame, imgsz=POSE_IMAGE_SIZE, conf=POSE_CONFIDENCE, device=device, verbose=False
            )[0]
        if result.keypoints is None:
            return []
        data = result.keypoints.data.cpu().numpy()
        size = (frame.shape[1], frame.shape[0])
        return [b for kps in data if (b := head_box(kps, size)) is not None]

    def _load(self) -> Any:
        with self._load_lock:
            if self._model is None and not self._failed:
                if not self._weights.is_file():
                    self._failed = True
                    log.warning(
                        "pose model missing, heads masked by box fraction", extra={"path": str(self._weights)}
                    )
                    return None
                try:
                    from ultralytics import YOLO  # type: ignore[attr-defined]  # noqa: PLC0415

                    self._model = YOLO(str(self._weights))
                except Exception:  # a broken model must not stop the video
                    self._failed = True
                    log.exception("pose model failed to load, heads masked by box fraction")
            return self._model


HEADS = HeadLocator()


def _pixelate(frame: Frame, box: Box) -> None:
    import cv2  # noqa: PLC0415

    x1, y1, x2, y2 = box
    roi = frame[y1:y2, x1:x2]
    bh = max(1, round(BLOCKS * (y2 - y1) / max(1, x2 - x1)))
    small = cv2.resize(roi, (BLOCKS, bh), interpolation=cv2.INTER_AREA)
    frame[y1:y2, x1:x2] = cv2.resize(small, (x2 - x1, y2 - y1), interpolation=cv2.INTER_NEAREST)


def _top_of(box: tuple[float, float, float, float], frame_size: tuple[int, int]) -> Box | None:
    w, h = frame_size
    x1, y1, x2 = max(0, int(box[0])), max(0, int(box[1])), min(w, int(box[2]))
    y2 = min(h, y1 + max(4, int((box[3] - box[1]) * HEAD_FRACTION)))
    return (x1, y1, x2, y2) if x2 - x1 >= 2 and y2 - y1 >= 2 else None  # noqa: PLR2004


def blur_heads(frame: Frame, detections: list[Detection], heads: list[Box] | None = None) -> Frame:
    """Pixelate every head: found heads, plus the top of any person box that has no found head inside."""
    size = (frame.shape[1], frame.shape[0])
    heads = list(heads or [])
    targets = list(heads)
    for d in detections:
        if d.label != "person":
            continue
        x1, y1, x2, y2 = d.box
        covered = any(
            x1 <= (hx1 + hx2) / 2 <= x2 and y1 <= (hy1 + hy2) / 2 <= y2 for hx1, hy1, hx2, hy2 in heads
        )
        if not covered and (top := _top_of(d.box, size)) is not None:
            targets.append(top)
    for box in targets:
        _pixelate(frame, box)
    return frame
