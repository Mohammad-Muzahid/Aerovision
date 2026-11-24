from cv.detection.types import Detection
from cv.tracking.history import TrackHistory


def person(track_id, x, conf=0.9):
    return Detection(0, "person", conf, (x, 0.0, x + 10, 100.0), track_id=track_id)


def test_trails_follow_the_foot_point_and_are_capped():
    h = TrackHistory(trail_length=3)
    for i in range(5):
        h.update([person(1, float(i))], now=float(i) / 10)
    assert h.trails()[1] == [(7.0, 100.0), (8.0, 100.0), (9.0, 100.0)]


def test_untracked_detections_are_ignored_and_unique_ids_counted():
    h = TrackHistory()
    h.update([person(None, 0), person(1, 0), person(2, 0)], now=0)
    h.update([person(1, 1)], now=0.1)
    assert h.unique_count == 2
    assert {t.track_id for t in h.active(now=0.1, within_seconds=0.05)} == {1}


def test_tracks_unseen_for_a_while_are_forgotten_but_still_counted():
    h = TrackHistory(forget_after_seconds=1.0)
    h.update([person(1, 0)], now=0)
    h.update([person(2, 0)], now=5)
    assert set(h.trails()) == {2}
    assert h.unique_count == 2
    h.clear()
    assert h.unique_count == 0
