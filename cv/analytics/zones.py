"""Zones: areas drawn on a camera's image (a queue, a check-in desk, a gate) and what happens inside them.

A person is in a zone when the bottom-centre of their box (where they stand) is inside the zone's polygon.
Points are stored normalised (0 to 1 of the image width and height) so a zone survives a resolution change.

Everything is counted from anonymous per-camera track IDs; nothing identifies a person.
"""

from __future__ import annotations

import threading
from collections import deque
from dataclasses import dataclass, field
from enum import StrEnum

from cv.detection.types import Detection

Point = tuple[float, float]


class ZoneKind(StrEnum):
    QUEUE = "queue"
    CHECK_IN = "check_in"
    SECURITY = "security"
    GATE = "gate"
    BAGGAGE = "baggage"
    GENERAL = "general"


class ZoneLevel(StrEnum):
    NORMAL = "normal"
    BUSY = "busy"  # at or above 80 % of capacity
    OVER = "over"  # above capacity
    UNSET = "unset"  # no capacity configured


BUSY_FRACTION = 0.8
MIN_POINTS = 3
FORGET_TRACK_SECONDS = 60.0


CUT_OFF = 0.98  # a box reaching this far down the image is cut off: the feet are not visible


def anchor(d: Detection, image_height: int) -> tuple[float, float]:
    """The point that decides whether a person is inside a zone: where they stand (bottom-centre of the box),
    or, when the box is cut off by the bottom of the image (close-up camera, feet not visible), the centre of
    the visible body."""
    return d.centre if d.box[3] >= image_height * CUT_OFF else d.foot_point


@dataclass(frozen=True)
class Zone:
    id: str
    camera_id: str
    name: str
    kind: ZoneKind
    points: tuple[Point, ...]  # normalised 0..1, at least three
    capacity: int | None = None  # people; None = no threshold

    def contains(self, x: float, y: float) -> bool:
        """Ray casting; (x, y) normalised."""
        inside = False
        pts = self.points
        j = len(pts) - 1
        for i, (xi, yi) in enumerate(pts):
            xj, yj = pts[j]
            if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
                inside = not inside
            j = i
        return inside


@dataclass
class ZoneStats:
    occupancy: int = 0
    peak: int = 0
    entries: int = 0
    exits: int = 0
    level: ZoneLevel = ZoneLevel.UNSET
    over_since: float | None = None  # monotonic time the zone went above capacity
    longest_dwell_seconds: float | None = None  # of the people inside now
    mean_dwell_seconds: float | None = None  # of completed visits in the last window
    completed_visits: int = 0


@dataclass
class _ZoneState:
    zone: Zone
    inside: dict[int, float] = field(default_factory=dict)  # track id -> time entered
    out_since: dict[int, float] = field(default_factory=dict)  # inside, but not seen in the zone since then
    visits: deque[tuple[float, float]] = field(default_factory=deque)  # (left at, dwell seconds)
    stats: ZoneStats = field(default_factory=ZoneStats)


class ZoneAnalyzer:
    """Per camera. ``update`` runs on the camera's processing thread; zones can be replaced at any time."""

    def __init__(self, visit_window_seconds: float = 1800.0, exit_grace_seconds: float = 1.5) -> None:
        self._lock = threading.Lock()
        self._states: dict[str, _ZoneState] = {}
        self._window = visit_window_seconds
        self._grace = exit_grace_seconds  # a track missing for a moment (occlusion) has not left yet
        self._last_seen: dict[int, float] = {}

    def set_zones(self, zones: list[Zone]) -> None:
        with self._lock:
            old = self._states
            self._states = {
                z.id: old[z.id] if z.id in old and old[z.id].zone.points == z.points else _ZoneState(z)
                for z in zones
            }
            for z in zones:  # name or capacity edits keep the counts
                self._states[z.id].zone = z

    def update(self, detections: list[Detection], size: tuple[int, int], now: float) -> None:
        w, h = size
        people = [
            (d.track_id, anchor(d, h)) for d in detections if d.label == "person" and d.track_id is not None
        ]
        visible = {tid for tid, _ in people}
        for tid in visible:
            self._last_seen[tid] = now
        with self._lock:
            for st in self._states.values():
                here = {tid for tid, (x, y) in people if st.zone.contains(x / w, y / h)}
                for tid in here - st.inside.keys():
                    st.inside[tid] = now
                    st.stats.entries += 1
                # a person leaves only after being out of the zone (or out of view) for the grace period, so
                # someone standing on the edge or briefly hidden does not count as leaving and coming back
                for tid in list(st.inside):
                    if tid in here:
                        st.out_since.pop(tid, None)
                        continue
                    # out of view: they left when last seen; in view but outside: from now
                    left = st.out_since.setdefault(
                        tid, now if tid in visible else self._last_seen.get(tid, now)
                    )
                    if now - left < self._grace:
                        continue
                    entered = st.inside.pop(tid)
                    del st.out_since[tid]
                    st.visits.append((left, left - entered))
                    st.stats.exits += 1
                while st.visits and now - st.visits[0][0] > self._window:
                    st.visits.popleft()
                self._refresh(st, now)
        for tid in [t for t, seen in self._last_seen.items() if now - seen > FORGET_TRACK_SECONDS]:
            del self._last_seen[tid]

    def snapshot(self) -> dict[str, ZoneStats]:
        with self._lock:
            return {zid: ZoneStats(**vars(st.stats)) for zid, st in self._states.items()}

    def overlay(self) -> list[tuple[tuple[Point, ...], str, ZoneLevel]]:
        """Polygons with a label ("Queue A  4/10") and level, for drawing on the frame."""
        with self._lock:
            out = []
            for st in self._states.values():
                cap = f"/{st.zone.capacity}" if st.zone.capacity is not None else ""
                out.append((st.zone.points, f"{st.zone.name}  {st.stats.occupancy}{cap}", st.stats.level))
            return out

    def _refresh(self, st: _ZoneState, now: float) -> None:
        s = st.stats
        s.occupancy = len(st.inside)
        s.peak = max(s.peak, s.occupancy)
        s.longest_dwell_seconds = round(now - min(st.inside.values()), 1) if st.inside else None
        s.completed_visits = len(st.visits)
        s.mean_dwell_seconds = round(sum(d for _, d in st.visits) / len(st.visits), 1) if st.visits else None
        cap = st.zone.capacity
        if cap is None:
            s.level, s.over_since = ZoneLevel.UNSET, None
        elif s.occupancy > cap:
            s.level = ZoneLevel.OVER
            s.over_since = s.over_since or now
        else:
            s.level = ZoneLevel.BUSY if s.occupancy >= BUSY_FRACTION * cap else ZoneLevel.NORMAL
            s.over_since = None
