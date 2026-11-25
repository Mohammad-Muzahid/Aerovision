from cv.analytics.zones import Zone, ZoneAnalyzer, ZoneKind, ZoneLevel
from cv.detection.types import Detection

SIZE = (1000, 1000)
LEFT_HALF = Zone("z1", "cam", "Queue", ZoneKind.QUEUE, ((0, 0), (0.5, 0), (0.5, 1), (0, 1)), capacity=2)


def person(tid, x, y=500.0):
    """A person standing at (x, y): the box's bottom-centre is the foot point."""
    return Detection(0, "person", 0.9, (x - 20, y - 200, x + 20, y), track_id=tid)


def test_polygon_containment_handles_concave_shapes():
    l_shape = Zone("z", "c", "L", ZoneKind.GENERAL, ((0, 0), (1, 0), (1, 0.3), (0.3, 0.3), (0.3, 1), (0, 1)))
    assert l_shape.contains(0.1, 0.9)
    assert l_shape.contains(0.9, 0.1)
    assert not l_shape.contains(0.9, 0.9)


def test_entries_exits_occupancy_and_dwell():
    a = ZoneAnalyzer()
    a.set_zones([LEFT_HALF])
    a.update([person(1, 100), person(2, 900)], SIZE, now=0)  # 1 inside, 2 outside
    s = a.snapshot()["z1"]
    assert (s.occupancy, s.entries, s.exits) == (1, 1, 0)
    a.update([person(1, 700), person(2, 900)], SIZE, now=12)  # 1 walks out after 12 s
    s = a.snapshot()["z1"]
    assert (s.occupancy, s.exits, s.mean_dwell_seconds, s.completed_visits) == (0, 1, 12.0, 1)
    assert s.peak == 1


def test_a_briefly_hidden_person_has_not_left():
    a = ZoneAnalyzer(exit_grace_seconds=1.5)
    a.set_zones([LEFT_HALF])
    a.update([person(1, 100)], SIZE, now=0)
    a.update([], SIZE, now=1.0)  # occluded for a second
    assert a.snapshot()["z1"].occupancy == 1
    a.update([], SIZE, now=3.0)  # gone for longer than the grace period
    s = a.snapshot()["z1"]
    assert (s.occupancy, s.exits) == (0, 1)


def test_capacity_levels():
    a = ZoneAnalyzer()
    a.set_zones([LEFT_HALF])  # capacity 2: busy at 80 % (2 people), over above 2
    a.update([person(1, 100)], SIZE, now=0)
    assert a.snapshot()["z1"].level is ZoneLevel.NORMAL
    a.update([person(1, 100), person(2, 200)], SIZE, now=1)
    assert a.snapshot()["z1"].level is ZoneLevel.BUSY
    a.update([person(1, 100), person(2, 200), person(3, 300)], SIZE, now=2)
    s = a.snapshot()["z1"]
    assert (s.level, s.over_since) == (ZoneLevel.OVER, 2)
    a.update([person(1, 100)], SIZE, now=5)  # the other two have been gone longer than the grace period
    assert a.snapshot()["z1"].over_since is None


def test_luggage_and_untracked_people_are_not_counted():
    a = ZoneAnalyzer()
    a.set_zones([LEFT_HALF])
    bag = Detection(28, "suitcase", 0.9, (80, 300, 120, 500), track_id=9)
    a.update([bag, person(None, 100)], SIZE, now=0)
    assert a.snapshot()["z1"].occupancy == 0


def test_renaming_a_zone_keeps_its_counts_but_moving_it_resets_them():
    a = ZoneAnalyzer()
    a.set_zones([LEFT_HALF])
    a.update([person(1, 100)], SIZE, now=0)
    renamed = Zone("z1", "cam", "Queue A", ZoneKind.QUEUE, LEFT_HALF.points, capacity=5)
    a.set_zones([renamed])
    assert a.snapshot()["z1"].entries == 1
    moved = Zone("z1", "cam", "Queue A", ZoneKind.QUEUE, ((0.5, 0), (1, 0), (1, 1), (0.5, 1)), capacity=5)
    a.set_zones([moved])
    assert a.snapshot()["z1"].entries == 0
    assert a.overlay()[0][1] == "Queue A  0/5"


def test_a_person_cut_off_at_the_bottom_counts_in_a_zone_drawn_to_the_edge():
    a = ZoneAnalyzer()
    a.set_zones([LEFT_HALF])  # reaches y = 1, the bottom edge
    a.update([person(1, 100, y=1000.0)], SIZE, now=0)  # box ends exactly on the bottom edge: feet not visible
    assert a.snapshot()["z1"].occupancy == 1
