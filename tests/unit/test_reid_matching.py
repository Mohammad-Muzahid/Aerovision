"""Two-threshold Re-ID matching and the camera transition graph (walking-time constraint)."""

import numpy as np
import pytest

from cv.reid.registry import CONFIRM_SAMPLES, MIN_SAMPLES, IdentityRegistry
from cv.reid.transitions import MAX_WALK_SPEED, TransitionGraph, polygon_gap

RNG = np.random.default_rng(3)
A = RNG.normal(size=512)
A /= np.linalg.norm(A)
_O = RNG.normal(size=512)
ORTHO = _O - (_O @ A) * A
ORTHO /= np.linalg.norm(ORTHO)


def at(similarity: float) -> np.ndarray:
    """A unit vector with exactly this cosine similarity to A."""
    return similarity * A + np.sqrt(1 - similarity**2) * ORTHO


def feed(reg: IdentityRegistry, cam: str, tid: int, v: np.ndarray, t: float, n: int) -> int | None:
    gid = None
    for k in range(n):
        gid = reg.observe(cam, tid, v, t + k * 0.1)
    return gid


def square(x: float, y: float, size: float = 4.0) -> list[tuple[float, float]]:
    return [(x, y), (x + size, y), (x + size, y + size), (x, y + size)]


def test_high_similarity_links_at_once() -> None:
    reg = IdentityRegistry(threshold=0.7, threshold_low=0.5)
    first = feed(reg, "a", 1, A, 0.0, MIN_SAMPLES)
    assert feed(reg, "b", 1, at(0.8), 20.0, MIN_SAMPLES) == first


def test_candidate_waits_for_more_evidence_then_links() -> None:
    reg = IdentityRegistry(threshold=0.7, threshold_low=0.5)
    first = feed(reg, "a", 1, A, 0.0, MIN_SAMPLES)
    assert feed(reg, "b", 1, at(0.6), 20.0, MIN_SAMPLES) is None  # between T_low and T_high: no label yet
    assert reg.snapshot(20.5).pending_tracks == 1
    assert feed(reg, "b", 1, at(0.6), 21.0, CONFIRM_SAMPLES - MIN_SAMPLES) == first
    assert reg.snapshot(22.0).pending_tracks == 0


def test_below_low_threshold_is_a_new_person() -> None:
    reg = IdentityRegistry(threshold=0.7, threshold_low=0.5)
    first = feed(reg, "a", 1, A, 0.0, MIN_SAMPLES)
    other = feed(reg, "b", 1, at(0.4), 20.0, MIN_SAMPLES)
    assert other is not None and other != first


def test_ambiguous_match_starts_a_new_identity_instead_of_merging() -> None:
    reg = IdentityRegistry(threshold=0.7, threshold_low=0.5)
    b = 0.9 * A + np.sqrt(1 - 0.81) * ORTHO  # second identity very like the first
    g1 = feed(reg, "a", 1, A, 0.0, MIN_SAMPLES)
    g2 = feed(reg, "a", 2, b, 0.0, MIN_SAMPLES)
    assert g1 != g2  # same camera, same time: two people
    mid = (A + b) / np.linalg.norm(A + b)  # equally like both
    assert feed(reg, "c", 1, mid, 30.0, MIN_SAMPLES) is None
    late = feed(reg, "c", 1, mid, 31.0, CONFIRM_SAMPLES)
    assert late not in (None, g1, g2)


def test_graph_distances() -> None:
    assert polygon_gap(square(0, 0), square(2, 2)) == 0.0  # overlap
    assert polygon_gap(square(0, 0), square(10, 0)) == pytest.approx(6.0)
    assert polygon_gap(square(0, 0, 10), square(2, 2, 2)) == 0.0  # one inside the other
    graph = TransitionGraph({"a": square(0, 0), "b": square(34, 0), "c": []})
    assert graph.min_seconds("a", "b") == pytest.approx(30 / MAX_WALK_SPEED, abs=0.1)
    assert graph.min_seconds("a", "c") is None  # no coverage: no constraint
    assert [(e.from_camera, e.to_camera) for e in graph.edges()] == [("a", "b")]


def test_unreachable_identity_is_not_linked() -> None:
    graph = TransitionGraph({"a": square(0, 0), "b": square(34, 0)})  # 30 m apart: at least 10 s
    reg = IdentityRegistry(threshold=0.7, threshold_low=0.5, graph=graph)
    first = feed(reg, "a", 1, A, 0.0, MIN_SAMPLES)
    too_soon = feed(reg, "b", 1, at(0.75), 2.0, MIN_SAMPLES)  # 2 s after leaving camera a
    assert too_soon is not None and too_soon != first
    assert reg.snapshot(3.0).refused_unreachable == 1
    later = feed(reg, "b", 2, A, 40.0, MIN_SAMPLES)
    assert later == first  # 40 s later the walk is possible


def test_overlapping_cameras_link_at_once() -> None:
    graph = TransitionGraph({"a": square(0, 0), "b": square(3, 0)})
    reg = IdentityRegistry(threshold=0.7, threshold_low=0.5, graph=graph)
    first = feed(reg, "a", 1, A, 0.0, MIN_SAMPLES)
    assert feed(reg, "b", 1, A, 0.5, MIN_SAMPLES) == first
