"""Live floor positions of people, fused across calibrated cameras.

Every processed frame, each calibrated camera reports its people; their foot points are mapped to the floor
(metres). A person with a Re-ID identity ("P12") seen by two or more cameras becomes one dot:

- each camera's foot estimate is weighted by how well that camera is calibrated (1 / error²), and a camera
  whose view cuts the person off at the bottom edge (feet hidden) gives no foot estimate;
- the head (top centre of the box) is triangulated across the cameras (``cv.multiview.geometry``). When the
  result is consistent (small reprojection error, a human height) the person's height is reported, and when
  the foot estimates disagree by more than ``DISAGREE_METRES`` or none is usable, the head position is used.

Without an identity each camera's track is its own dot. The service also keeps short trails and a
density grid (person-seconds per cell over the last few minutes).

Positions exist only in memory and only while people are in view (plus a short trail).
"""

from __future__ import annotations

import threading
from collections import defaultdict, deque
from dataclasses import dataclass

import numpy as np

from cv.calibration.homography import Calibration, coverage
from cv.detection.types import Detection
from cv.multiview.geometry import CameraPose, pose_from_homography, triangulate

FLOOR_SIZE = (6.0, 5.0)  # metres, until a floor plan is loaded (3D Spatial View: your rooms)
FRESH_SECONDS = 1.5  # an observation older than this no longer places a person
TRAIL_SECONDS = 15.0
TRAIL_STEP_SECONDS = 0.5
CELL_METRES = 0.5  # density squares for rooms
LARGE_CELL_METRES = 2.0  # a floor larger than LARGE_FLOOR_METRES on a side: coarser squares
LARGE_FLOOR_METRES = 60.0
DENSITY_WINDOW_SECONDS = 300.0
DENSITY_STEP_SECONDS = 1.0
EDGE_PIXELS = 4  # a box this close to the bottom edge hides the feet
MIN_ERROR_M = 0.05  # floor on a calibration's error so one "perfect" camera cannot take all the weight
DISAGREE_METRES = 1.5  # foot estimates further apart than this: trust the triangulated head instead
MAX_REPROJECTION = 0.04  # of the image height: a larger head reprojection error means a bad match
HEIGHT_RANGE = (0.8, 2.3)  # metres; a triangulated head outside this is rejected


@dataclass(frozen=True)
class _Sighting:
    x: float  # foot on the floor, metres
    y: float
    feet_hidden: bool  # the box touches the bottom edge: x, y is only roughly right
    t: float
    head: tuple[float, float]  # pixels
    size: tuple[int, int]


@dataclass(frozen=True)
class FloorPerson:
    id: str  # "P12" (Re-ID) or "<camera>:<track>"
    x: float
    y: float
    cameras: list[str]
    trail: list[tuple[float, float]]
    height_m: float | None = None  # triangulated from 2+ cameras, None otherwise
    method: str = "single"  # "single", "fused" (weighted feet) or "triangulated" (head across cameras)


@dataclass(frozen=True)
class FloorCamera:
    camera_id: str
    error_m: float
    coverage: list[tuple[float, float]]
    position: tuple[float, float, float] | None = None  # estimated camera position and height, metres
    hfov_deg: float | None = None
    focal_estimated: bool = False


@dataclass(frozen=True)
class FloorSnapshot:
    width: float
    height: float
    cell: float
    people: list[FloorPerson]
    cameras: list[FloorCamera]
    density: list[tuple[int, int, float]]  # (column, row, person-seconds) over the window
    window_seconds: float


class FloorMap:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.size: tuple[float, float] = FLOOR_SIZE  # metres; the whole floor plan (all rooms)
        self.cell = CELL_METRES
        self._calibrations: dict[str, Calibration] = {}
        self._seen: dict[str, dict[str, _Sighting]] = defaultdict(dict)  # id → camera → latest sighting
        self._poses: dict[str, CameraPose] = {}
        self._trails: dict[str, deque[tuple[float, float, float]]] = defaultdict(lambda: deque(maxlen=64))
        self._density: deque[tuple[float, dict[tuple[int, int], int]]] = deque()
        self._last_density = 0.0

    def set_calibration(self, cal: Calibration) -> None:
        with self._lock:
            self._calibrations[cal.camera_id] = cal
            self._poses.pop(cal.camera_id, None)

    def remove_calibration(self, camera_id: str) -> None:
        with self._lock:
            self._calibrations.pop(camera_id, None)
            self._poses.pop(camera_id, None)
            for cams in self._seen.values():
                cams.pop(camera_id, None)

    def calibration(self, camera_id: str) -> Calibration | None:
        with self._lock:
            return self._calibrations.get(camera_id)

    def calibrations(self) -> list[Calibration]:
        with self._lock:
            return list(self._calibrations.values())

    def update(
        self,
        camera_id: str,
        detections: list[Detection],
        size: tuple[int, int],
        labels: dict[int, str],
        now: float,
    ) -> None:
        cal = self.calibration(camera_id)
        if cal is None:
            return
        people = [d for d in detections if d.label == "person" and d.track_id is not None]
        if not people:
            return
        w, h = size
        feet = np.array([[d.foot_point[0] / w, d.foot_point[1] / h] for d in people])
        floor = cal.to_floor(feet)
        with self._lock:
            pose = self._poses.get(camera_id)
            if pose is None or pose.size != size:
                self._poses[camera_id] = pose_from_homography(
                    camera_id, cal.homography, size, cal.floor_points
                )
            for d, (x, y) in zip(people, floor, strict=True):
                if np.isnan(x) or np.isnan(y):
                    continue
                key = labels.get(d.track_id, f"{camera_id}:{d.track_id}")  # type: ignore[arg-type]
                hidden = d.box[3] >= h - EDGE_PIXELS
                head = ((d.box[0] + d.box[2]) / 2, d.box[1])
                self._seen[key][camera_id] = _Sighting(float(x), float(y), hidden, now, head, size)

    def snapshot(self, now: float) -> FloorSnapshot:
        with self._lock:
            people: list[FloorPerson] = []
            for key in list(self._seen):
                fresh = {c: v for c, v in self._seen[key].items() if now - v.t <= FRESH_SECONDS}
                if not fresh:
                    if all(now - v.t > TRAIL_SECONDS for v in self._seen[key].values()):
                        del self._seen[key]
                        self._trails.pop(key, None)
                    continue
                placed = self._place(fresh)
                if placed is None:
                    continue
                x, y, height, method = placed
                trail = self._trails[key]
                if not trail or now - trail[-1][2] >= TRAIL_STEP_SECONDS:
                    trail.append((x, y, now))
                while trail and now - trail[0][2] > TRAIL_SECONDS:
                    trail.popleft()
                people.append(
                    FloorPerson(
                        key,
                        round(x, 2),
                        round(y, 2),
                        sorted(fresh),
                        [(round(a, 2), round(b, 2)) for a, b, _ in trail],
                        None if height is None else round(height, 2),
                        method,
                    )
                )
            self._sample_density(people, now)
            totals: dict[tuple[int, int], float] = defaultdict(float)
            for _, cells in self._density:
                for cell, n in cells.items():
                    totals[cell] += n * DENSITY_STEP_SECONDS
            cameras = []
            for c in self._calibrations.values():
                pose = self._poses.get(c.camera_id)
                cameras.append(
                    FloorCamera(
                        c.camera_id,
                        c.error_m,
                        [(round(a, 2), round(b, 2)) for a, b in coverage(c)],
                        None
                        if pose is None
                        else (
                            round(pose.position[0], 2),
                            round(pose.position[1], 2),
                            round(pose.position[2], 2),
                        ),
                        None if pose is None else round(pose.hfov_deg, 1),
                        False if pose is None else pose.focal_estimated,
                    )
                )
        return FloorSnapshot(
            self.size[0],
            self.size[1],
            self.cell,
            sorted(people, key=lambda p: p.id),
            cameras,
            sorted((cx, cy, v) for (cx, cy), v in totals.items()),
            DENSITY_WINDOW_SECONDS,
        )

    def _place(self, fresh: dict[str, _Sighting]) -> tuple[float, float, float | None, str] | None:
        """Floor position, height and method for one person from their fresh sightings (lock held)."""
        # a camera that sees the feet beats one that cuts them off; with none, the rough estimates are used
        feet = [(c, v) for c, v in fresh.items() if not v.feet_hidden] or list(fresh.items())
        rough = all(v.feet_hidden for _, v in feet)
        foot_xy: tuple[float, float] | None = None
        spread = 0.0
        if feet:
            cals = self._calibrations
            weights = np.array(
                [1 / max(cals[c].error_m if c in cals else MIN_ERROR_M, MIN_ERROR_M) ** 2 for c, _ in feet]
            )
            pts = np.array([[v.x, v.y] for _, v in feet])
            fx, fy = (weights[:, None] * pts).sum(axis=0) / weights.sum()
            foot_xy = (float(fx), float(fy))
            spread = (
                float(np.max(np.linalg.norm(pts - pts.mean(axis=0), axis=1))) * 2 if len(feet) > 1 else 0.0
            )
        head = self._head(fresh)
        if head is not None and (foot_xy is None or rough or spread > DISAGREE_METRES):
            return head[0], head[1], head[2], "triangulated"
        if foot_xy is None:
            return None
        method = "fused" if len(feet) > 1 else "single"
        return foot_xy[0], foot_xy[1], None if head is None else head[2], method

    def _head(self, fresh: dict[str, _Sighting]) -> tuple[float, float, float] | None:
        cams = [c for c in fresh if c in self._poses and self._poses[c].size == fresh[c].size]
        if len(cams) < 2:  # noqa: PLR2004
            return None
        tri = triangulate([self._poses[c] for c in cams], [fresh[c].head for c in cams])
        if tri is None:
            return None
        if any(e > MAX_REPROJECTION * fresh[c].size[1] for e, c in zip(tri.errors_px, cams, strict=True)):
            return None
        x, y, z = tri.point
        if not HEIGHT_RANGE[0] <= z <= HEIGHT_RANGE[1]:
            return None
        return x, y, z

    def set_size(self, size: tuple[float, float]) -> None:
        """The floor people are placed on (width, depth in metres: all rooms). Density restarts when its
        squares change, because old squares no longer line up."""
        with self._lock:
            cell = CELL_METRES if max(size) <= LARGE_FLOOR_METRES else LARGE_CELL_METRES
            if (size, cell) != (self.size, self.cell):
                if cell != self.cell:
                    self._density.clear()
                self.size, self.cell = size, cell

    def _sample_density(self, people: list[FloorPerson], now: float) -> None:  # caller holds the lock
        if now - self._last_density < DENSITY_STEP_SECONDS:
            return
        self._last_density = now
        cells: dict[tuple[int, int], int] = defaultdict(int)
        for p in people:
            if 0 <= p.x < self.size[0] and 0 <= p.y < self.size[1]:
                cells[(int(p.x // self.cell), int(p.y // self.cell))] += 1
        self._density.append((now, dict(cells)))
        while self._density and now - self._density[0][0] > DENSITY_WINDOW_SECONDS:
            self._density.popleft()
