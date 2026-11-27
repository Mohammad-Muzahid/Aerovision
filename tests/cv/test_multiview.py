"""Multi-view geometry and floor fusion, checked on synthetic cameras whose true pose is known."""

from __future__ import annotations

import numpy as np
import pytest

from cv.calibration.homography import Calibration, solve
from cv.detection.types import Detection
from cv.multiview.geometry import DEFAULT_HFOV_DEG, pose_from_homography, triangulate
from cv.spatial.floor import FloorMap

W, H = 1280, 720
FLOOR = [(2.0, 3.0), (8.0, 3.0), (8.0, 9.0), (2.0, 9.0), (5.0, 6.0)]


def camera(centre: tuple[float, float, float], target: tuple[float, float, float], f: float) -> np.ndarray:
    c = np.array(centre)
    fwd = np.array(target) - c
    fwd /= np.linalg.norm(fwd)
    right = np.cross(fwd, [0.0, 0.0, 1.0])
    right /= np.linalg.norm(right)
    rot = np.vstack([right, np.cross(fwd, right), fwd])
    k = np.array([[f, 0, W / 2], [0, f, H / 2], [0, 0, 1]])
    return k @ np.hstack([rot, (-rot @ c)[:, None]])


def pixel(p: np.ndarray, point: tuple[float, float, float]) -> tuple[float, float]:
    x = p @ np.append(point, 1.0)
    return float(x[0] / x[2]), float(x[1] / x[2])


def calibrate(name: str, p: np.ndarray) -> Calibration:
    image = [(pixel(p, (x, y, 0.0))[0] / W, pixel(p, (x, y, 0.0))[1] / H) for x, y in FLOOR]
    return solve(name, image, FLOOR)


CAM_A = camera((5.0, -2.0, 3.0), (5.0, 5.0, 0.0), 900.0)
CAM_B = camera((12.0, 6.0, 2.6), (5.0, 6.0, 0.0), 700.0)


def test_pose_recovers_focal_and_camera_position() -> None:
    pose = pose_from_homography("a", calibrate("a", CAM_A).homography, (W, H), FLOOR)
    assert pose.focal_estimated
    assert pose.focal_px == pytest.approx(900.0, rel=1e-3)
    assert pose.position == pytest.approx((5.0, -2.0, 3.0), abs=1e-3)
    assert pose.project(np.array([[2.0, 3.0, 0.0]]))[0] == pytest.approx(
        pixel(CAM_A, (2.0, 3.0, 0.0)), abs=0.1
    )


def test_triangulates_a_head_from_two_cameras() -> None:
    poses = [
        pose_from_homography(n, calibrate(n, p).homography, (W, H), FLOOR)
        for n, p in (("a", CAM_A), ("b", CAM_B))
    ]
    head = (6.2, 5.1, 1.75)
    tri = triangulate(poses, [pixel(CAM_A, head), pixel(CAM_B, head)])
    assert tri is not None
    assert tri.point == pytest.approx(head, abs=1e-3)
    assert max(tri.errors_px) < 0.01


def test_noisy_clicks_still_give_a_close_height() -> None:
    rng = np.random.default_rng(7)
    poses = []
    for n, p in (("a", CAM_A), ("b", CAM_B)):
        image = [
            (
                (pixel(p, (x, y, 0.0))[0] + rng.normal(0, 2)) / W,
                (pixel(p, (x, y, 0.0))[1] + rng.normal(0, 2)) / H,
            )
            for x, y in FLOOR
        ]
        poses.append(pose_from_homography(n, solve(n, image, FLOOR).homography, (W, H), FLOOR))
    head = (5.5, 6.5, 1.7)
    tri = triangulate(poses, [pixel(CAM_A, head), pixel(CAM_B, head)])
    assert tri is not None
    assert tri.point[2] == pytest.approx(1.7, abs=0.15)  # 2-pixel click noise on both calibrations


def test_one_view_is_not_enough() -> None:
    pose = pose_from_homography("a", calibrate("a", CAM_A).homography, (W, H), FLOOR)
    assert triangulate([pose], [(1.0, 2.0)]) is None


def test_top_down_camera_falls_back_to_default_field_of_view() -> None:
    # looking straight down, the floor is parallel to the image: the focal length cannot be recovered
    down = np.array([[900.0, 0, W / 2], [0, 900.0, H / 2], [0, 0, 1]]) @ np.hstack(
        [np.diag([1.0, 1.0, 1.0]), np.array([[-5.0], [-6.0], [12.0]])]
    )
    image = [(pixel(down, (x, y, 0.0))[0] / W, pixel(down, (x, y, 0.0))[1] / H) for x, y in FLOOR]
    pose = pose_from_homography("d", solve("d", image, FLOOR).homography, (W, H), FLOOR)
    assert not pose.focal_estimated
    assert pose.hfov_deg == pytest.approx(DEFAULT_HFOV_DEG)


def person(p: np.ndarray, foot: tuple[float, float], height: float, track: int) -> Detection:
    top = pixel(p, (foot[0], foot[1], height))
    bottom = pixel(p, (foot[0], foot[1], 0.0))
    half = abs(bottom[1] - top[1]) * 0.2
    centre = (top[0] + bottom[0]) / 2  # a real box is upright: its centre is between head and feet
    return Detection(0, "person", 0.9, (centre - half, top[1], centre + half, bottom[1]), track)


def test_floor_triangulates_a_person_seen_by_two_cameras() -> None:
    floor = FloorMap()
    floor.set_size((20.0, 20.0))
    floor.set_calibration(calibrate("a", CAM_A))
    floor.set_calibration(calibrate("b", CAM_B))
    floor.update("a", [person(CAM_A, (6.0, 5.0), 1.8, 1)], (W, H), {1: "P1"}, 10.0)
    floor.update("b", [person(CAM_B, (6.0, 5.0), 1.8, 4)], (W, H), {4: "P1"}, 10.0)
    snap = floor.snapshot(10.1)
    assert len(snap.people) == 1
    p = snap.people[0]
    assert p.cameras == ["a", "b"]
    assert (p.x, p.y) == pytest.approx((6.0, 5.0), abs=0.15)
    assert p.height_m == pytest.approx(1.8, abs=0.1)
    assert p.method == "fused"
    cams = {c.camera_id: c for c in snap.cameras}
    assert cams["a"].position == pytest.approx((5.0, -2.0, 3.0), abs=0.01)


def test_floor_uses_the_head_when_one_camera_cuts_off_the_feet() -> None:
    floor = FloorMap()
    floor.set_size((20.0, 20.0))
    floor.set_calibration(calibrate("a", CAM_A))
    floor.set_calibration(calibrate("b", CAM_B))
    a = person(CAM_A, (6.0, 5.0), 1.8, 1)
    clipped = Detection(0, "person", 0.9, (a.box[0], a.box[1], a.box[2], float(H)), 1)  # feet below the frame
    b = person(CAM_B, (6.0, 5.0), 1.8, 4)
    floor.update("a", [clipped], (W, H), {1: "P1"}, 10.0)
    floor.update("b", [b], (W, H), {4: "P1"}, 10.0)
    p = floor.snapshot(10.1).people[0]
    assert p.method == "single"  # only camera b sees the feet, so only b places them
    assert (p.x, p.y) == pytest.approx((6.0, 5.0), abs=0.15)  # an upright box is only roughly the person
    assert p.height_m == pytest.approx(1.8, abs=0.1)


def test_unlinked_tracks_stay_separate() -> None:
    floor = FloorMap()
    floor.set_size((20.0, 20.0))
    floor.set_calibration(calibrate("a", CAM_A))
    floor.update("a", [person(CAM_A, (6.0, 5.0), 1.7, 1)], (W, H), {}, 1.0)
    p = floor.snapshot(1.1).people[0]
    assert p.id == "a:1"
    assert p.height_m is None
