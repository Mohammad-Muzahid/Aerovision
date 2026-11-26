"""Room mode (your room as the floor) and the 3D scan's geometry."""

import numpy as np
import pytest

from cv.spatial import depth as depth_mod
from cv.spatial.floor import CELL_METRES, FLOOR_SIZE, ROOM_CELL_METRES, FloorMap


def test_room_mode_changes_the_floor_and_density_squares():
    floor = FloorMap()
    assert floor.snapshot(0.0).width == FLOOR_SIZE[0]
    floor.set_plan((6.0, 4.5))
    snap = floor.snapshot(0.0)
    assert (snap.width, snap.height, snap.cell) == (6.0, 4.5, ROOM_CELL_METRES)
    floor.set_plan(None)
    assert floor.snapshot(0.0).cell == CELL_METRES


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
