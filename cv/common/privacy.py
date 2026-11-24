"""Privacy masking on the video the dashboard shows (Phase 9).

Each person's head area (top ``HEAD_FRACTION`` of the box) is pixelated before boxes are drawn, so faces are
not visible in the live view or in stills sent to the VLM. Detection, tracking and Re-ID run on the original
frame (Re-ID uses clothing appearance, which stays visible); nothing is recorded either way.
"""

from __future__ import annotations

from cv.detection.types import Detection
from video.sources.base import Frame

HEAD_FRACTION = 0.22
BLOCKS = 6  # pixel blocks across a head: unrecognisable, still shows that someone is there


def blur_heads(frame: Frame, detections: list[Detection]) -> Frame:
    import cv2  # noqa: PLC0415

    h, w = frame.shape[:2]
    for d in detections:
        if d.label != "person":
            continue
        x1, y1, x2, y2 = (int(v) for v in d.box)
        x1, x2 = max(0, x1), min(w, x2)
        y1 = max(0, y1)
        y2 = min(h, y1 + max(4, int((d.box[3] - d.box[1]) * HEAD_FRACTION)))
        if x2 - x1 < 2 or y2 - y1 < 2:  # noqa: PLR2004
            continue
        roi = frame[y1:y2, x1:x2]
        bw = max(1, BLOCKS)
        bh = max(1, round(BLOCKS * (y2 - y1) / max(1, x2 - x1)))
        small = cv2.resize(roi, (bw, bh), interpolation=cv2.INTER_AREA)
        frame[y1:y2, x1:x2] = cv2.resize(small, (x2 - x1, y2 - y1), interpolation=cv2.INTER_NEAREST)
    return frame
