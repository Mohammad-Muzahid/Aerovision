"""Keeps a short trail of positions for each track so the view can draw where an object came from.

Tracks are anonymous integers that exist only in memory. Nothing here identifies a person.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

from cv.detection.types import Detection


@dataclass
class Track:
    track_id: int
    label: str
    first_seen: float
    last_seen: float
    confidence: float
    points: deque[tuple[float, float]] = field(default_factory=deque)

    @property
    def age_seconds(self) -> float:
        return self.last_seen - self.first_seen


class TrackHistory:
    def __init__(self, trail_length: int = 40, forget_after_seconds: float = 2.0) -> None:
        self._trail_length = trail_length
        self._forget_after = forget_after_seconds
        self._tracks: dict[int, Track] = {}
        self._unique_ids: set[int] = set()

    def update(self, detections: list[Detection], now: float) -> None:
        for d in detections:
            if d.track_id is None:
                continue
            track = self._tracks.get(d.track_id)
            if track is None:
                track = Track(d.track_id, d.label, now, now, d.confidence, deque(maxlen=self._trail_length))
                self._tracks[d.track_id] = track
                self._unique_ids.add(d.track_id)
            track.last_seen, track.confidence, track.label = now, d.confidence, d.label
            track.points.append(d.foot_point)
        for tid in [t for t, tr in self._tracks.items() if now - tr.last_seen > self._forget_after]:
            del self._tracks[tid]

    def active(self, now: float, within_seconds: float = 0.5) -> list[Track]:
        """Tracks seen in the last ``within_seconds``, newest first."""
        live = [t for t in self._tracks.values() if now - t.last_seen <= within_seconds]
        return sorted(live, key=lambda t: t.first_seen, reverse=True)

    def trails(self) -> dict[int, list[tuple[float, float]]]:
        return {tid: list(t.points) for tid, t in self._tracks.items()}

    @property
    def unique_count(self) -> int:
        """How many distinct track IDs this camera has seen since it started (not distinct people:
        one person who leaves and returns gets a new ID until cross-camera Re-ID arrives in Phase 3)."""
        return len(self._unique_ids)

    def clear(self) -> None:
        self._tracks.clear()
        self._unique_ids.clear()
