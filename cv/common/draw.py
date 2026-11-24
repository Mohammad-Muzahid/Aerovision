"""Draws boxes, track IDs and trails on a frame for the live view. Colours follow the object class."""

from __future__ import annotations

import cv2

from cv.detection.types import Detection
from video.sources.base import Frame

# BGR. Person = sky blue (the dashboard accent), luggage = warm colours.
CLASS_COLOURS: dict[str, tuple[int, int, int]] = {
    "person": (248, 189, 56),
    "backpack": (94, 197, 34),
    "handbag": (182, 92, 236),
    "suitcase": (36, 191, 251),
}
DEFAULT_COLOUR = (200, 200, 200)


def annotate(
    frame: Frame,
    detections: list[Detection],
    trails: dict[int, list[tuple[float, float]]],
) -> Frame:
    out = frame.copy()
    h = out.shape[0]
    thick = max(1, round(h / 360))
    scale = max(0.4, h / 1200)
    colours_by_track = {d.track_id: CLASS_COLOURS.get(d.label, DEFAULT_COLOUR) for d in detections}
    for tid, points in trails.items():
        colour = colours_by_track.get(tid)
        if colour is None or len(points) < 2:  # noqa: PLR2004  only trails of objects visible now
            continue
        for i in range(1, len(points)):
            p0 = (int(points[i - 1][0]), int(points[i - 1][1]))
            p1 = (int(points[i][0]), int(points[i][1]))
            cv2.line(out, p0, p1, colour, thick, cv2.LINE_AA)
    for d in detections:
        colour = CLASS_COLOURS.get(d.label, DEFAULT_COLOUR)
        x1, y1, x2, y2 = (int(v) for v in d.box)
        cv2.rectangle(out, (x1, y1), (x2, y2), colour, thick + 1, cv2.LINE_AA)
        tag = f"{d.label} #{d.track_id}" if d.track_id is not None else d.label
        text = f"{tag}  {d.confidence:.2f}"
        (tw, th), base = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, scale, thick)
        top = max(0, y1 - th - base - 6)
        cv2.rectangle(out, (x1, top), (x1 + tw + 8, top + th + base + 6), colour, -1)
        cv2.putText(
            out,
            text,
            (x1 + 4, top + th + 3),
            cv2.FONT_HERSHEY_SIMPLEX,
            scale,
            (16, 16, 16),
            thick,
            cv2.LINE_AA,
        )
    return out
