import numpy as np
import pytest

from cv.calibration.homography import CalibrationError, coverage, solve
from cv.detection.types import Detection
from cv.spatial.floor import FloorMap

pytest.importorskip("cv2")

# a camera looking down at a 10 m x 10 m square, perspective-squeezed
IMG = [(0.1, 0.9), (0.9, 0.9), (0.7, 0.5), (0.3, 0.5)]
FLOOR = [(10.0, 20.0), (20.0, 20.0), (20.0, 10.0), (10.0, 10.0)]


def test_solve_maps_clicked_points_exactly():
    cal = solve("cam", IMG, FLOOR)
    assert cal.error_m < 0.01
    out = cal.to_floor(np.array(IMG))
    assert np.allclose(out, FLOOR, atol=0.01)


def test_points_above_the_horizon_are_not_on_the_floor():
    cal = solve("cam", IMG, FLOOR)
    assert np.isnan(cal.to_floor(np.array([[0.5, 0.0]]))).all()


def test_coverage_is_a_polygon_from_the_bottom_edge():
    poly = coverage(solve("cam", IMG, FLOOR))
    assert len(poly) >= 4
    assert all(np.isfinite(poly).all() for _ in [0])


@pytest.mark.parametrize(
    ("img", "floor", "message"),
    [
        (IMG[:3], FLOOR[:3], "At least 4"),
        (IMG, FLOOR[:3], "matching"),
        ([(0.1, 0.1), (0.2, 0.2), (0.3, 0.3), (0.4, 0.4)], FLOOR, "one line"),
        ([(1.5, 0.1), *IMG[1:]], FLOOR, "inside the image"),
    ],
)
def test_bad_input_is_explained(img, floor, message):
    with pytest.raises(CalibrationError, match=message):
        solve("cam", img, floor)


def person(tid, x1, y1, x2, y2):
    return Detection(class_id=0, label="person", confidence=0.9, box=(x1, y1, x2, y2), track_id=tid)


def test_floor_map_fuses_one_identity_seen_by_two_cameras():
    floor = FloorMap()
    floor.set_size((40.0, 30.0))
    floor.set_calibration(solve("a", IMG, FLOOR))
    floor.set_calibration(solve("b", IMG, FLOOR))
    # foot point at image (0.5, 0.9) on a 100 x 100 frame on both cameras
    floor.update("a", [person(1, 45, 50, 55, 90)], (100, 100), {1: "P7"}, now=1.0)
    floor.update("b", [person(4, 45, 50, 55, 90)], (100, 100), {4: "P7"}, now=1.0)
    floor.update("b", [person(5, 25, 50, 35, 90)], (100, 100), {}, now=1.0)
    snap = floor.snapshot(1.2)
    ids = {p.id: p for p in snap.people}
    assert set(ids) == {"P7", "b:5"}
    assert ids["P7"].cameras == ["a", "b"]
    assert ids["P7"].x == pytest.approx(15.0, abs=0.1)
    assert ids["P7"].y == pytest.approx(20.0, abs=0.1)
    assert snap.density  # sampled on the first snapshot
    assert len(snap.cameras) == 2


def test_floor_map_forgets_people_out_of_view_and_ignores_uncalibrated_cameras():
    floor = FloorMap()
    floor.update("x", [person(1, 45, 50, 55, 90)], (100, 100), {}, now=0.0)
    assert floor.snapshot(0.1).people == []
    floor.set_calibration(solve("a", IMG, FLOOR))
    floor.update("a", [person(1, 45, 50, 55, 90)], (100, 100), {}, now=0.0)
    assert len(floor.snapshot(0.5).people) == 1
    assert floor.snapshot(5.0).people == []
