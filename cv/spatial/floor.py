"""Live floor positions of people, fused across calibrated cameras.

Every processed frame, each calibrated camera reports its people; their foot points are mapped to the floor
(metres). A person with a Re-ID identity ("P12") seen by two cameras becomes one dot at the mean of both
estimates; without an identity each camera's track is its own dot. The service also keeps short trails and a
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

FLOOR_SIZE = (6.0, 5.0)  # metres, until a floor plan is loaded (3D Spatial View: your rooms)
FRESH_SECONDS = 1.5  # an observation older than this no longer places a person
TRAIL_SECONDS = 15.0
TRAIL_STEP_SECONDS = 0.5
CELL_METRES = 0.5  # density squares for rooms
LARGE_CELL_METRES = 2.0  # a floor larger than LARGE_FLOOR_METRES on a side: coarser squares
LARGE_FLOOR_METRES = 60.0
DENSITY_WINDOW_SECONDS = 300.0
DENSITY_STEP_SECONDS = 1.0


@dataclass(frozen=True)
class FloorPerson:
    id: str  # "P12" (Re-ID) or "<camera>:<track>"
    x: float
    y: float
    cameras: list[str]
    trail: list[tuple[float, float]]


@dataclass(frozen=True)
class FloorCamera:
    camera_id: str
    error_m: float
    coverage: list[tuple[float, float]]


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
        self._seen: dict[str, dict[str, tuple[float, float, float]]] = defaultdict(dict)  # id → cam → x,y,t
        self._trails: dict[str, deque[tuple[float, float, float]]] = defaultdict(lambda: deque(maxlen=64))
        self._density: deque[tuple[float, dict[tuple[int, int], int]]] = deque()
        self._last_density = 0.0

    def set_calibration(self, cal: Calibration) -> None:
        with self._lock:
            self._calibrations[cal.camera_id] = cal

    def remove_calibration(self, camera_id: str) -> None:
        with self._lock:
            self._calibrations.pop(camera_id, None)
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
            for d, (x, y) in zip(people, floor, strict=True):
                if np.isnan(x) or np.isnan(y):
                    continue
                key = labels.get(d.track_id, f"{camera_id}:{d.track_id}")  # type: ignore[arg-type]
                self._seen[key][camera_id] = (float(x), float(y), now)

    def snapshot(self, now: float) -> FloorSnapshot:
        with self._lock:
            people: list[FloorPerson] = []
            for key in list(self._seen):
                fresh = {c: v for c, v in self._seen[key].items() if now - v[2] <= FRESH_SECONDS}
                if not fresh:
                    if all(now - v[2] > TRAIL_SECONDS for v in self._seen[key].values()):
                        del self._seen[key]
                        self._trails.pop(key, None)
                    continue
                x = float(np.mean([v[0] for v in fresh.values()]))
                y = float(np.mean([v[1] for v in fresh.values()]))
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
                    )
                )
            self._sample_density(people, now)
            totals: dict[tuple[int, int], float] = defaultdict(float)
            for _, cells in self._density:
                for cell, n in cells.items():
                    totals[cell] += n * DENSITY_STEP_SECONDS
            cameras = [
                FloorCamera(c.camera_id, c.error_m, [(round(a, 2), round(b, 2)) for a, b in coverage(c)])
                for c in self._calibrations.values()
            ]
        return FloorSnapshot(
            self.size[0],
            self.size[1],
            self.cell,
            sorted(people, key=lambda p: p.id),
            cameras,
            sorted((cx, cy, v) for (cx, cy), v in totals.items()),
            DENSITY_WINDOW_SECONDS,
        )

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
