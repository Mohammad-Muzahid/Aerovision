"""Image-to-floor calibration for one camera (a ground-plane homography).

People stand on the floor, so a single 3x3 homography ``H`` maps the floor as seen in the image to the floor
plan. It is estimated from at least four point pairs the operator clicks: a spot in the camera image and the
same spot on the terminal map. A person's foot point (bottom centre of the box) mapped through ``H`` is their
floor position in metres.

Limits: accurate only on the floor plane, worse far from the clicked points and when feet are hidden.
Lens distortion is not corrected (fine for phone and laptop cameras at this scale; a checkerboard intrinsic
calibration would be the next step).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

MIN_PAIRS = 4
_EPS = 1e-9
MAX_COVERAGE_M = 40.0  # how far from the bottom edge the drawn coverage reaches
MAX_FLOOR_DISTANCE = 1000.0  # metres; anything further is a point at or above the horizon


class CalibrationError(ValueError):
    pass


@dataclass(frozen=True)
class Calibration:
    camera_id: str
    image_points: list[tuple[float, float]]  # normalised 0-1 (x right, y down)
    floor_points: list[tuple[float, float]]  # metres on the terminal floor plan
    homography: list[list[float]]  # normalised image → floor metres
    error_m: float  # mean distance between clicked floor points and where H puts them

    def to_floor(self, points: np.ndarray) -> np.ndarray:
        """Maps an (n, 2) array of normalised image points to floor metres; rows that do not land on the
        floor (at or above the horizon) come back as NaN."""
        return project(np.asarray(self.homography, dtype=np.float64), points)


def project(h: np.ndarray, points: np.ndarray) -> np.ndarray:
    pts = np.asarray(points, dtype=np.float64).reshape(-1, 2)
    homog = np.hstack([pts, np.ones((len(pts), 1))]) @ h.T
    w = homog[:, 2:3]
    with np.errstate(divide="ignore", invalid="ignore"):
        out = homog[:, :2] / w
    bad = (w[:, 0] <= _EPS) | ~np.isfinite(out).all(axis=1) | (np.abs(out) > MAX_FLOOR_DISTANCE).any(axis=1)
    out[bad] = np.nan
    result: np.ndarray = out
    return result


def solve(
    camera_id: str, image_points: list[tuple[float, float]], floor_points: list[tuple[float, float]]
) -> Calibration:
    if len(image_points) != len(floor_points):
        raise CalibrationError("Every image point needs a matching map point.")
    if len(image_points) < MIN_PAIRS:
        raise CalibrationError(f"At least {MIN_PAIRS} point pairs are needed.")
    if any(not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0) for x, y in image_points):
        raise CalibrationError("Image points must be inside the image (0 to 1).")
    import cv2  # noqa: PLC0415  needs OpenCV (cv extra)

    src = np.asarray(image_points, dtype=np.float64)
    dst = np.asarray(floor_points, dtype=np.float64)
    if _collinear(src) or _collinear(dst):
        raise CalibrationError("Points must not all lie on one line; spread them over the floor.")
    h, _ = cv2.findHomography(src, dst, 0)
    if h is None or not np.isfinite(h).all():
        raise CalibrationError("Those points do not describe a floor; check each pair matches.")
    # H is only defined up to scale, sign included: make w positive for points the camera sees
    if (np.hstack([src.mean(axis=0), 1.0]) @ h[2]) < 0:
        h = -h
    mapped = project(h, src)
    if np.isnan(mapped).any():
        raise CalibrationError("Some image points map behind the camera; check each pair matches.")
    error = float(np.mean(np.linalg.norm(mapped - dst, axis=1)))
    return Calibration(
        camera_id,
        [(float(x), float(y)) for x, y in src],
        [(float(x), float(y)) for x, y in dst],
        [[float(v) for v in row] for row in h],
        round(error, 3),
    )


def coverage(cal: Calibration, steps: int = 12) -> list[tuple[float, float]]:
    """The floor area the camera sees, as a polygon in metres (image rows from the bottom to the horizon)."""
    h = np.asarray(cal.homography, dtype=np.float64)
    left: list[tuple[float, float]] = []
    right: list[tuple[float, float]] = []
    for i in range(steps + 1):
        v = 1.0 - i / steps
        pts = project(h, np.array([[0.0, v], [1.0, v]]))
        if np.isnan(pts).any():
            break
        if left and np.linalg.norm(pts.mean(axis=0) - np.mean([left[0], right[0]], axis=0)) > MAX_COVERAGE_M:
            break  # rows near the horizon reach very far; beyond this a person is a few pixels tall
        left.append((float(pts[0, 0]), float(pts[0, 1])))
        right.append((float(pts[1, 0]), float(pts[1, 1])))
    return left + right[::-1] if len(left) >= 2 else []  # noqa: PLR2004


def _collinear(points: np.ndarray) -> bool:
    centred = points - points.mean(axis=0)
    s = np.linalg.svd(centred, compute_uv=False)
    return bool(s[-1] < 1e-6 * max(float(s[0]), 1e-12))
