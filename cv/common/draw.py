"""Draws boxes, track IDs and trails on a frame for the live view. Colours follow the object class."""

from __future__ import annotations

from collections.abc import Sequence

import cv2

from cv.detection.types import Detection
from video.sources.base import Frame

# BGR. Person = sky blue (the dashboard accent), luggage = warm colours.
CLASS_COLOURS: dict[str, tuple[int, int, int]] = {
    "person": (248, 189, 56),
    "backpack": (94, 197, 34),
    "handbag": (182, 92, 236),
    "suitcase": (36, 191, 251),
    "trolley": (0, 140, 255),
    "wheelchair": (255, 255, 255),
    "car": (160, 160, 160),
    "bus": (160, 160, 160),
    "truck": (160, 160, 160),
}
DEFAULT_COLOUR = (200, 200, 200)


def annotate(
    frame: Frame,
    detections: list[Detection],
    trails: dict[int, list[tuple[float, float]]],
    labels: dict[int, str] | None = None,
) -> Frame:
    """Boxes, trails and labels. ``labels`` maps a track ID to its cross-camera identity ("P12")."""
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
        if labels and d.track_id in labels:
            tag = f"{d.label} {labels[d.track_id]} #{d.track_id}"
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


ZONE_COLOURS: dict[str, tuple[int, int, int]] = {  # BGR, by zone level
    "normal": (94, 197, 34),
    "busy": (11, 158, 245),
    "over": (68, 68, 239),
    "unset": (184, 163, 148),
}


def draw_zones(frame: Frame, zones: Sequence[tuple[tuple[tuple[float, float], ...], str, str]]) -> Frame:
    """Zone outlines with a translucent fill and a label; points are normalised 0..1. Draws in place."""
    if not zones:
        return frame
    import numpy as np  # noqa: PLC0415

    h, w = frame.shape[:2]
    thick = max(1, round(h / 400))
    scale = max(0.4, h / 1300)
    fill = frame.copy()
    polys = []
    for points, label, level in zones:
        colour = ZONE_COLOURS.get(str(level), ZONE_COLOURS["unset"])
        pts = np.array([[round(x * w), round(y * h)] for x, y in points], dtype=np.int32)
        cv2.fillPoly(fill, [pts], colour)
        polys.append((pts, label, colour))
    cv2.addWeighted(fill, 0.18, frame, 0.82, 0, dst=frame)
    for pts, label, colour in polys:
        cv2.polylines(frame, [pts], isClosed=True, color=colour, thickness=thick + 1, lineType=cv2.LINE_AA)
        x, y = int(pts[:, 0].min()), int(pts[:, 1].min())
        (tw, th), base = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, scale, thick)
        y = max(th + base + 6, y)
        cv2.rectangle(frame, (x, y - th - base - 6), (x + tw + 8, y), colour, -1)
        cv2.putText(
            frame,
            label,
            (x + 4, y - base - 3),
            cv2.FONT_HERSHEY_SIMPLEX,
            scale,
            (16, 16, 16),
            thick,
            cv2.LINE_AA,
        )
    return frame
