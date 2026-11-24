import numpy as np

from cv.reid.registry import MIN_SAMPLES, IdentityRegistry, camera_counts


def unit(seed: int, noise: float = 0.0, base: int | None = None) -> np.ndarray:
    rng = np.random.default_rng(seed)
    v = np.random.default_rng(base if base is not None else seed).normal(size=512)
    v = v + noise * rng.normal(size=512)
    return (v / np.linalg.norm(v)).astype(np.float32)


def feed(reg: IdentityRegistry, cam: str, tid: int, person: int, t: float, n: int = MIN_SAMPLES):
    gid = None
    for k in range(n):
        gid = reg.observe(cam, tid, unit(1000 * person + k + tid, noise=0.3, base=person), t + k * 0.5)
    return gid


def test_no_identity_until_enough_samples():
    reg = IdentityRegistry()
    assert reg.observe("a", 1, unit(1), 0.0) is None
    assert reg.labels("a") == {}


def test_same_person_on_two_cameras_gets_one_identity_and_a_handover():
    reg = IdentityRegistry(threshold=0.6)
    g1 = feed(reg, "a", 1, person=7, t=0.0)
    g2 = feed(reg, "b", 5, person=7, t=20.0)
    assert g1 == g2
    snap = reg.snapshot(30.0)
    assert snap.cross_camera == 1
    assert snap.linked_tracks == 1
    assert [(h.from_camera, h.to_camera, h.count) for h in snap.handovers] == [("a", "b", 1)]
    assert snap.handovers[0].mean_transit_seconds is not None
    assert snap.identities[0].cameras == ["a", "b"]


def test_different_people_get_different_identities():
    reg = IdentityRegistry(threshold=0.6)
    assert feed(reg, "a", 1, person=1, t=0) != feed(reg, "b", 2, person=2, t=0)
    assert reg.snapshot(5).cross_camera == 0


def test_one_identity_cannot_be_two_live_tracks_on_the_same_camera():
    reg = IdentityRegistry(threshold=0.6)
    g1 = feed(reg, "a", 1, person=3, t=0)
    g2 = feed(reg, "a", 2, person=3, t=1)  # same look, same camera, both live: must be two people
    assert g1 != g2


def test_overlapping_views_do_not_count_back_and_forth_handovers():
    reg = IdentityRegistry(threshold=0.6)
    feed(reg, "a", 1, person=4, t=0)
    feed(reg, "b", 9, person=4, t=1)
    for k in range(10):  # both cameras keep updating the same person
        reg.observe("a", 1, unit(4, noise=0.2, base=4), 3 + k)
        reg.observe("b", 9, unit(4, noise=0.2, base=4), 3 + k)
    assert sum(h.count for h in reg.snapshot(15).handovers) == 1


def test_identities_expire_after_ttl_and_labels_show_global_ids():
    reg = IdentityRegistry(ttl_seconds=60)
    gid = feed(reg, "a", 1, person=5, t=0)
    assert reg.labels("a") == {1: f"P{gid}"}
    assert camera_counts(reg.snapshot(2)) == {"a": 1}
    assert reg.snapshot(1000).identities == []


def test_forget_camera_drops_live_tracks_but_keeps_identity():
    reg = IdentityRegistry()
    feed(reg, "a", 1, person=6, t=0)
    reg.forget_camera("a")
    assert reg.labels("a") == {}
    assert len(reg.snapshot(2).identities) == 1
