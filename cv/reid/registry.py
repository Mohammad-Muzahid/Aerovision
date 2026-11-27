"""Cross-camera identities: links per-camera track IDs that belong to the same person.

Each camera's tracker gives a person an anonymous track ID that is only valid on that camera. This registry
collects appearance vectors (from ``OsnetEmbedder``) for every person track; once a track has a few of them
it is matched to a *global identity*:

- the track's mean vector is compared (cosine similarity) with every identity's prototype;
- identities already held by another live track on the same camera are skipped (one person cannot be in two
  places in one image);
- identities the person could not have walked from in the time since they were last seen are skipped
  (``TransitionGraph``: camera A two seconds ago, camera B 30 m away);
- two thresholds decide: a best match at or above ``threshold`` (T_high) is reused at once; one between
  ``threshold_low`` (T_low) and T_high is a *candidate*: the track waits, unlabelled, until it has
  ``CONFIRM_SAMPLES`` vectors and is matched again on their mean; below T_low a new identity starts. A best
  match within ``MARGIN`` of the second best is ambiguous and also waits, then starts a new identity rather
  than risk merging two people (a split ID costs less than a merged one).

Once assigned, a track keeps its identity (no flicker); the identity's prototype keeps learning from it.

Privacy: no images are stored, only the 512-number vectors, and only in memory. An identity is forgotten
``ttl_seconds`` after it was last seen. Global IDs are anonymous counters ("P12"), never names.
"""

from __future__ import annotations

import threading
from collections import Counter, defaultdict, deque
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np

from cv.reid.transitions import TransitionGraph

MIN_SAMPLES = 3  # vectors a track needs before it is matched: one bad crop must not decide an identity
TRACK_FORGET_SECONDS = 5.0  # a track not updated for this long is treated as gone
PROTOTYPE_MOMENTUM = 0.9  # how slowly an identity's prototype follows new vectors
CONFIRM_SAMPLES = 8  # vectors a candidate (T_low ≤ similarity < T_high) needs before it is decided
MARGIN = 0.05  # the best match must beat the second best by this much


@dataclass
class _Track:
    camera_id: str
    track_id: int
    vectors: list[np.ndarray] = field(default_factory=list)
    mean: np.ndarray | None = None
    global_id: int | None = None
    last_seen: float = 0.0
    pending: bool = False  # a candidate match is waiting for more evidence
    refused: bool = False  # a similar identity was ruled out as unreachable (counted once per track)


@dataclass
class _Identity:
    global_id: int
    prototype: np.ndarray
    first_seen: float
    last_seen: float
    cameras: list[str]  # in the order they were visited (consecutive repeats removed)
    last_camera_seen: dict[str, float]
    sightings: int = 1
    match_similarity: float | None = None  # similarity when a track was last linked to it from elsewhere


@dataclass(frozen=True)
class IdentityView:
    global_id: str
    first_seen: float
    last_seen: float
    cameras: list[str]
    current_cameras: list[str]
    sightings: int
    match_similarity: float | None


@dataclass(frozen=True)
class Handover:
    from_camera: str
    to_camera: str
    count: int
    mean_transit_seconds: float | None


@dataclass(frozen=True)
class ReidSnapshot:
    active_people: int
    identities: list[IdentityView]
    cross_camera: int
    handovers: list[Handover]
    linked_tracks: int
    new_identities: int
    pending_tracks: int = 0  # candidates waiting for more evidence now
    refused_unreachable: int = 0  # tracks where a similar identity was ruled out by walking time


def label(global_id: int) -> str:
    return f"P{global_id}"


class IdentityRegistry:
    def __init__(
        self,
        threshold: float = 0.6,
        ttl_seconds: float = 1800.0,
        threshold_low: float = 0.45,
        graph: TransitionGraph | None = None,
    ) -> None:
        self.threshold = threshold  # T_high
        self.threshold_low = min(threshold_low, threshold)  # T_low
        self.ttl_seconds = ttl_seconds
        self.graph = graph or TransitionGraph()
        self._refused = 0
        self._lock = threading.Lock()
        self._tracks: dict[tuple[str, int], _Track] = {}
        self._identities: dict[int, _Identity] = {}
        self._next_id = 1
        self._transits: dict[tuple[str, str], deque[float]] = defaultdict(lambda: deque(maxlen=200))
        self._linked = 0  # tracks matched to an identity that already existed
        self._created = 0
        # called as on_handover(from_camera, to_camera, transit_seconds) outside the lock (event bus)
        self.on_handover: Callable[[str, str, float], None] | None = None
        self._pending: list[tuple[str, str, float]] = []

    # ── input ────────────────────────────────────────────────────────────────────────────────────────
    def observe(self, camera_id: str, track_id: int, vector: np.ndarray, now: float) -> int | None:
        """Adds one appearance vector for a track. Returns its global ID once it has one."""
        with self._lock:
            self._expire(now)
            key = (camera_id, track_id)
            track = self._tracks.get(key)
            if track is None:
                track = self._tracks[key] = _Track(camera_id, track_id)
            track.last_seen = now
            track.vectors.append(vector)
            del track.vectors[:-20]  # a rolling sample is enough and keeps memory flat
            mean = np.mean(track.vectors, axis=0)
            track.mean = mean / max(float(np.linalg.norm(mean)), 1e-12)
            if track.global_id is None or track.global_id not in self._identities:  # new, or expired
                if len(track.vectors) < MIN_SAMPLES:
                    return None
                track.global_id = self._assign(track, now)
                track.pending = track.global_id is None
                if track.global_id is None:
                    return None
            self._touch(self._identities[track.global_id], track, now)
            gid = track.global_id
            pending, self._pending = self._pending, []
        if self.on_handover is not None:
            for a, b, seconds in pending:
                self.on_handover(a, b, seconds)
        return gid

    def seen(self, camera_id: str, track_ids: list[int], now: float) -> None:
        """Marks tracks as still in view (cheap; called every frame, vectors are sampled less often)."""
        with self._lock:
            for tid in track_ids:
                track = self._tracks.get((camera_id, tid))
                if track is not None:
                    track.last_seen = now
                    identity = self._identities.get(track.global_id) if track.global_id else None
                    if identity is not None:
                        identity.last_seen = now
                        identity.last_camera_seen[camera_id] = now

    def forget_camera(self, camera_id: str) -> None:
        """Drops a camera's live tracks (camera stopped or reconnected); identities stay until they expire."""
        with self._lock:
            for key in [k for k in self._tracks if k[0] == camera_id]:
                del self._tracks[key]

    # ── output ───────────────────────────────────────────────────────────────────────────────────────
    def labels(self, camera_id: str) -> dict[int, str]:
        with self._lock:
            return {
                t.track_id: label(t.global_id)
                for t in self._tracks.values()
                if t.camera_id == camera_id and t.global_id is not None
            }

    def snapshot(self, now: float, limit: int = 100) -> ReidSnapshot:
        with self._lock:
            self._expire(now)
            live = {
                t.global_id
                for t in self._tracks.values()
                if t.global_id is not None and now - t.last_seen < TRACK_FORGET_SECONDS
            }
            current: dict[int, set[str]] = defaultdict(set)
            for t in self._tracks.values():
                if t.global_id is not None and now - t.last_seen < TRACK_FORGET_SECONDS:
                    current[t.global_id].add(t.camera_id)
            ordered = sorted(self._identities.values(), key=lambda i: i.last_seen, reverse=True)
            views = [
                IdentityView(
                    global_id=label(i.global_id),
                    first_seen=i.first_seen,
                    last_seen=i.last_seen,
                    cameras=list(i.cameras),
                    current_cameras=sorted(current.get(i.global_id, set())),
                    sightings=i.sightings,
                    match_similarity=i.match_similarity,
                )
                for i in ordered[:limit]
            ]
            handovers = [
                Handover(a, b, len(times), round(float(np.mean(times)), 1) if times else None)
                for (a, b), times in sorted(self._transits.items(), key=lambda kv: -len(kv[1]))
                if times
            ]
            return ReidSnapshot(
                active_people=len(live),
                identities=views,
                cross_camera=sum(1 for i in self._identities.values() if len(set(i.cameras)) > 1),
                handovers=handovers,
                linked_tracks=self._linked,
                new_identities=self._created,
                pending_tracks=sum(
                    1 for t in self._tracks.values() if t.pending and now - t.last_seen < TRACK_FORGET_SECONDS
                ),
                refused_unreachable=self._refused,
            )

    # ── internals (caller holds the lock) ────────────────────────────────────────────────────────────
    def _assign(self, track: _Track, now: float) -> int | None:
        """The identity for a track, or None when a candidate match needs more evidence first."""
        assert track.mean is not None  # noqa: S101  set by observe() before this is called
        taken = {
            t.global_id
            for t in self._tracks.values()
            if t.camera_id == track.camera_id
            and t is not track
            and t.global_id is not None
            and now - t.last_seen < TRACK_FORGET_SECONDS
        }
        scored: list[tuple[float, int]] = []
        for identity in self._identities.values():
            if identity.global_id in taken:
                continue
            sim = float(identity.prototype @ track.mean)
            if sim < self.threshold_low:
                continue
            if not self._reachable(identity, track.camera_id, now):
                if not track.refused:
                    track.refused = True
                    self._refused += 1
                continue
            scored.append((sim, identity.global_id))
        scored.sort(reverse=True)
        best_id: int | None = None
        best_sim = 0.0
        if scored:
            best_sim, gid = scored[0]
            clear = len(scored) == 1 or best_sim - scored[1][0] >= MARGIN
            if clear and best_sim >= self.threshold:
                best_id = gid
            elif len(track.vectors) < CONFIRM_SAMPLES:
                return None  # candidate or ambiguous: wait for more crops
            elif clear:
                best_id = gid  # still a candidate on the mean of more crops: accepted
        if best_id is not None:
            identity = self._identities[best_id]
            identity.match_similarity = round(best_sim, 3)
            self._linked += 1
            # a handover is counted once, when a track on another camera is linked; tracks updating in
            # turn from overlapping views must not count as walking back and forth
            if identity.cameras[-1] != track.camera_id:
                previous = identity.cameras[-1]
                left = identity.last_camera_seen.get(previous, now)
                transit = max(0.0, now - left)
                self._transits[(previous, track.camera_id)].append(transit)
                self._pending.append((previous, track.camera_id, round(transit, 2)))
                identity.cameras.append(track.camera_id)
            return best_id
        gid = self._next_id
        self._next_id += 1
        self._identities[gid] = _Identity(
            gid, track.mean.copy(), now, now, [track.camera_id], {track.camera_id: now}
        )
        self._created += 1
        return gid

    def _reachable(self, identity: _Identity, camera_id: str, now: float) -> bool:
        if (
            camera_id in identity.last_camera_seen
            and now - identity.last_camera_seen[camera_id] < TRACK_FORGET_SECONDS
        ):
            return True  # seen here a moment ago
        last = max(identity.last_camera_seen, key=lambda c: identity.last_camera_seen[c])
        return self.graph.reachable(last, camera_id, now - identity.last_camera_seen[last])

    def _touch(self, identity: _Identity, track: _Track, now: float) -> None:
        assert track.mean is not None  # noqa: S101
        proto = PROTOTYPE_MOMENTUM * identity.prototype + (1 - PROTOTYPE_MOMENTUM) * track.mean
        identity.prototype = proto / max(float(np.linalg.norm(proto)), 1e-12)
        identity.last_seen = now
        identity.last_camera_seen[track.camera_id] = now
        identity.sightings += 1

    def _expire(self, now: float) -> None:
        for key in [k for k, t in self._tracks.items() if now - t.last_seen > self.ttl_seconds]:
            del self._tracks[key]
        for gid in [g for g, i in self._identities.items() if now - i.last_seen > self.ttl_seconds]:
            del self._identities[gid]


def camera_counts(snapshot: ReidSnapshot) -> Counter[str]:
    """People currently in view per camera, counted once per identity."""
    return Counter(c for i in snapshot.identities for c in i.current_cameras)
