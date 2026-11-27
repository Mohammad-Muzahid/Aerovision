"""Multi-view geometry: camera poses from floor calibrations, and triangulation of points seen by 2+ cameras.

A floor calibration is a homography ``H`` (normalised image → floor metres). For a pinhole camera the
inverse, floor → pixel, equals ``K [r1 r2 t]`` up to scale, where ``K`` holds the focal length and
``r1, r2, t`` are the first two rotation columns and the translation. From it this module recovers:

- the focal length, from the two constraints a rotation imposes (``r1 ⟂ r2`` and ``|r1| = |r2|``), assuming
  square pixels and the principal point at the image centre; when the clicked points do not pin it down (for
  example a camera looking straight down) a 60° horizontal field of view is assumed and reported as such;
- the full projection matrix ``P = K [r1 r2 r3 t]``, with ``r3`` chosen so the camera is above the floor
  (z is height in metres, up);
- the camera's position and height above the floor, a sanity check an operator can compare with reality.

``triangulate`` intersects the rays of the same point (for example a person's head) from several cameras with
the linear DLT method and reports the reprojection error per view, so a bad match can be rejected.

Limits: lens distortion is not modelled, and the pose is only as good as the clicked points.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

DEFAULT_HFOV_DEG = 60.0
MIN_HFOV_DEG, MAX_HFOV_DEG = 15.0, 130.0  # focal lengths outside this are a failed estimate, not a lens
_EPS = 1e-12


@dataclass(frozen=True)
class CameraPose:
    camera_id: str
    size: tuple[int, int]  # image width, height in pixels the pose is for
    focal_px: float
    focal_estimated: bool  # False: the default field of view was assumed
    projection: np.ndarray  # 3x4, floor metres (x, y, height) → pixels
    position: tuple[float, float, float]  # camera centre on the floor plan, height in metres

    @property
    def hfov_deg(self) -> float:
        return float(np.degrees(2 * np.arctan(self.size[0] / 2 / self.focal_px)))

    def project(self, points: np.ndarray) -> np.ndarray:
        """(n, 3) floor points (metres) → (n, 2) pixels."""
        pts = np.asarray(points, dtype=np.float64).reshape(-1, 3)
        homog = np.hstack([pts, np.ones((len(pts), 1))]) @ self.projection.T
        out: np.ndarray = homog[:, :2] / homog[:, 2:3]
        return out


def _focal(g: np.ndarray) -> float | None:
    """Focal length (pixels) from G = K[r1 r2 t] with K = diag(f, f, 1), or None when ill-conditioned.

    Both rotation constraints are linear in u = 1/f²; they are solved together by least squares, so a
    constraint that is nearly 0 = 0 for this view (for example r1 ⟂ r2 when the camera looks straight along
    a floor axis) carries little weight instead of deciding the result.
    """
    g = g / np.linalg.norm(g)
    (a1, a2, _), (b1, b2, _), (c1, c2, _) = g
    coeff = np.array([a1 * a2 + b1 * b2, a1 * a1 + b1 * b1 - a2 * a2 - b2 * b2])
    rhs = -np.array([c1 * c2, c1 * c1 - c2 * c2])
    denom = float(coeff @ coeff)
    if denom < _EPS:
        return None
    u = float(coeff @ rhs) / denom
    return float(1 / np.sqrt(u)) if u > 0 else None


def pose_from_homography(
    camera_id: str,
    homography: list[list[float]] | np.ndarray,
    size: tuple[int, int],
    floor_points: list[tuple[float, float]] | None = None,
) -> CameraPose:
    w, h = size
    h_norm = np.asarray(homography, dtype=np.float64)
    to_pixel = np.diag([float(w), float(h), 1.0])
    centre = np.array([[1.0, 0.0, -w / 2], [0.0, 1.0, -h / 2], [0.0, 0.0, 1.0]])
    g = centre @ to_pixel @ np.linalg.inv(h_norm)  # floor → centred pixels, up to scale

    def focal_ok(f: float) -> bool:
        fov = np.degrees(2 * np.arctan(w / 2 / f))
        return bool(MIN_HFOV_DEG <= fov <= MAX_HFOV_DEG)

    f_est = _focal(g)
    estimated = f_est is not None and focal_ok(f_est)
    f = f_est if estimated and f_est is not None else (w / 2) / np.tan(np.radians(DEFAULT_HFOV_DEG / 2))

    k = np.array([[f, 0.0, w / 2], [0.0, f, h / 2], [0.0, 0.0, 1.0]])
    m = np.diag([1 / f, 1 / f, 1.0]) @ g
    scale = 2.0 / (np.linalg.norm(m[:, 0]) + np.linalg.norm(m[:, 1]))
    # the floor points the operator clicked are in front of the camera: their depth must be positive
    probe = np.mean(floor_points, axis=0) if floor_points else np.zeros(2)
    if (m @ np.array([probe[0], probe[1], 1.0]))[2] * scale < 0:
        scale = -scale
    r1, r2, t = m[:, 0] * scale, m[:, 1] * scale, m[:, 2] * scale
    # nearest true rotation to [r1 r2 cross(r1, r2)] (the clicked points are noisy)
    u, _, vt = np.linalg.svd(np.column_stack([r1, r2, np.cross(r1, r2)]))
    rot = u @ vt
    if np.linalg.det(rot) < 0:
        rot = u @ np.diag([1.0, 1.0, -1.0]) @ vt
    r1, r2, r3 = rot[:, 0], rot[:, 1], rot[:, 2]
    centre_world = -np.column_stack([r1, r2, r3]).T @ t
    if centre_world[2] < 0:  # the floor plan is x right, y down: "up" is whichever side the camera is on
        r3 = -r3
        centre_world[2] = -centre_world[2]
    projection = k @ np.column_stack([r1, r2, r3, t])
    return CameraPose(
        camera_id,
        (w, h),
        float(f),
        bool(estimated),
        projection,
        (float(centre_world[0]), float(centre_world[1]), float(centre_world[2])),
    )


@dataclass(frozen=True)
class Triangulation:
    point: tuple[float, float, float]  # floor x, y and height, metres
    errors_px: list[float]  # reprojection error per view


def triangulate(poses: list[CameraPose], pixels: list[tuple[float, float]]) -> Triangulation | None:
    """Linear (DLT) triangulation of one point seen at ``pixels[i]`` by ``poses[i]``; needs 2+ views."""
    if len(poses) < 2 or len(poses) != len(pixels):  # noqa: PLR2004
        return None
    rows = []
    for pose, (x, y) in zip(poses, pixels, strict=True):
        p = pose.projection
        rows.append(x * p[2] - p[0])
        rows.append(y * p[2] - p[1])
    a = np.asarray(rows)
    a /= np.maximum(np.linalg.norm(a, axis=1, keepdims=True), _EPS)
    _, _, vt = np.linalg.svd(a)
    x_h = vt[-1]
    if abs(x_h[3]) < _EPS:
        return None
    point = x_h[:3] / x_h[3]
    errors = [
        float(np.linalg.norm(pose.project(point)[0] - np.asarray(px)))
        for pose, px in zip(poses, pixels, strict=True)
    ]
    return Triangulation((float(point[0]), float(point[1]), float(point[2])), errors)
