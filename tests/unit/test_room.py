"""Room mode (your room as the floor) and the 3D scan's geometry."""

import numpy as np
import pytest

from backend.services.floor_layout import FloorLayout, default_layout
from cv.spatial import depth as depth_mod
from cv.spatial.floor import CELL_METRES, FLOOR_SIZE, LARGE_CELL_METRES, FloorMap


def test_the_floor_is_the_size_of_all_rooms():
    floor = FloorMap()
    assert floor.snapshot(0.0).width == FLOOR_SIZE[0]
    floor.set_size((6.0, 4.5))
    snap = floor.snapshot(0.0)
    assert (snap.width, snap.height, snap.cell) == (6.0, 4.5, CELL_METRES)
    floor.set_size((120.0, 40.0))
    assert floor.snapshot(0.0).cell == LARGE_CELL_METRES


def test_layout_size_covers_rooms_side_by_side_and_drawn_walls():
    hall = {"id": "r2", "name": "Hall", "x": 6, "y": 0, "width": 3, "depth": 8}
    plan = FloorLayout.model_validate({"rooms": [*default_layout(6, 5).model_dump()["rooms"], hall]})
    assert plan.size() == (9.0, 8.0)
    plan = FloorLayout.model_validate({**plan.model_dump(), "walls": [{"x1": 0, "y1": 9, "x2": 4, "y2": 9}]})
    assert plan.size() == (9.0, 9.0)


def test_rooms_may_share_a_wall_but_not_overlap():
    room = {"id": "r1", "name": "Office", "x": 0, "y": 0, "width": 6, "depth": 5}
    FloorLayout.model_validate({"rooms": [room, {**room, "id": "r2", "name": "Store", "x": 6}]})  # touching
    with pytest.raises(ValueError, match="overlap"):
        FloorLayout.model_validate({"rooms": [room, {**room, "id": "r2", "name": "Store", "x": 3}]})
    with pytest.raises(ValueError, match="same id"):
        FloorLayout.model_validate({"rooms": [room, {**room, "x": 6}]})


def test_back_projection_puts_a_flat_wall_at_its_depth():
    wall = np.full((3, 5), 2.0)  # every pixel 2 m away
    pts = back_project = depth_mod.back_project(wall, 90.0)
    assert np.allclose(back_project[..., 2], 2.0)
    assert np.allclose(pts[1, 2], [0, 0, 2])  # image centre: straight ahead
    # 90° FOV: the image edge is as far to the side as it is away (tan 45° = 1), for the outer pixel centres
    f = 2.5 / np.tan(np.radians(45))
    assert pts[1, 4, 0] == pytest.approx(2 * 2.0 / f)
    assert pts[0, 2, 1] > 0 > pts[2, 2, 1]  # y up


def test_scan_explains_a_missing_model(tmp_path):
    with pytest.raises(depth_mod.DepthUnavailableError, match="make depth"):
        depth_mod.DepthScanner(tmp_path).scan(b"x", 70.0)
