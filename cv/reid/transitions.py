"""Camera transition graph: the least time a person needs to walk from one camera's view to another's.

Built from the floor calibrations: each calibrated camera's coverage on the floor plan is a polygon, and the
shortest walk between two cameras is the gap between their polygons (zero when they overlap) at
``MAX_WALK_SPEED``. Re-ID uses it to refuse a match a person could not have made: someone last seen on
camera A two seconds ago cannot appear on camera B 30 m away.

The gap is a straight line on the floor plan, so it is a lower bound (walls make real walks longer). A camera
without a calibration has no known position: pairs with it are not constrained.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

MAX_WALK_SPEED = 3.0  # metres per second: a hurried passenger jogging; walking is about 1.3
SLACK_SECONDS = 1.0  # clock and detection delays: never refuse a match by less than this


@dataclass(frozen=True)
class Edge:
    from_camera: str
    to_camera: str
    distance_m: float  # gap between the two coverage areas on the floor plan
    min_seconds: float  # least walking time, distance / MAX_WALK_SPEED


def _point_in(poly: np.ndarray, p: np.ndarray) -> bool:
    inside = False
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        if (a[1] > p[1]) != (b[1] > p[1]):
            x = a[0] + (p[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
            if p[0] < x:
                inside = not inside
    return inside


def _seg_dist(p: np.ndarray, a: np.ndarray, b: np.ndarray) -> float:
    ab = b - a
    t = 0.0 if not ab.any() else float(np.clip((p - a) @ ab / (ab @ ab), 0.0, 1.0))
    return float(np.linalg.norm(p - (a + t * ab)))


def _cross(o: np.ndarray, a: np.ndarray, b: np.ndarray) -> float:
    return float((a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]))


def _segments_cross(a: np.ndarray, b: np.ndarray, c: np.ndarray, d: np.ndarray) -> bool:
    return _cross(a, b, c) * _cross(a, b, d) < 0 and _cross(c, d, a) * _cross(c, d, b) < 0


def polygon_gap(p: list[tuple[float, float]], q: list[tuple[float, float]]) -> float:
    """Shortest distance between two polygons; 0 when they touch, overlap or one holds the other."""
    a, b = np.asarray(p, dtype=np.float64), np.asarray(q, dtype=np.float64)
    if len(a) < 3 or len(b) < 3:  # noqa: PLR2004
        return 0.0
    if _point_in(a, b[0]) or _point_in(b, a[0]):
        return 0.0
    edges_a = [(a[i], a[(i + 1) % len(a)]) for i in range(len(a))]
    edges_b = [(b[i], b[(i + 1) % len(b)]) for i in range(len(b))]
    if any(_segments_cross(s, e, u, v) for s, e in edges_a for u, v in edges_b):
        return 0.0
    a_to_b = (_seg_dist(pt, u, v) for pt in a for u, v in edges_b)
    b_to_a = (_seg_dist(pt, s, e) for pt in b for s, e in edges_a)
    return min(*a_to_b, *b_to_a)


class TransitionGraph:
    """Least walking times between calibrated cameras. Rebuilt whenever a calibration changes."""

    def __init__(self, coverage: dict[str, list[tuple[float, float]]] | None = None) -> None:
        self._edges: dict[tuple[str, str], Edge] = {}
        self.rebuild(coverage or {})

    def rebuild(self, coverage: dict[str, list[tuple[float, float]]]) -> None:
        edges: dict[tuple[str, str], Edge] = {}
        cams = sorted(c for c, poly in coverage.items() if len(poly) >= 3)  # noqa: PLR2004
        for i, a in enumerate(cams):
            for b in cams[i + 1 :]:
                gap = polygon_gap(coverage[a], coverage[b])
                edge = round(gap, 2), round(gap / MAX_WALK_SPEED, 1)
                edges[(a, b)] = Edge(a, b, *edge)
                edges[(b, a)] = Edge(b, a, *edge)
        self._edges = edges

    def min_seconds(self, a: str, b: str) -> float | None:
        """Least time from camera ``a`` to ``b``; None when either camera has no position (no constraint)."""
        if a == b:
            return 0.0
        edge = self._edges.get((a, b))
        return None if edge is None else edge.min_seconds

    def reachable(self, a: str, b: str, elapsed: float) -> bool:
        need = self.min_seconds(a, b)
        return need is None or elapsed + SLACK_SECONDS >= need

    def edges(self) -> list[Edge]:
        return [e for (a, b), e in sorted(self._edges.items()) if a < b]
