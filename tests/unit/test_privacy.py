import numpy as np
import pytest

from cv.detection.types import Detection

pytest.importorskip("cv2")


def test_heads_are_pixelated_and_the_rest_is_untouched():
    from cv.common.privacy import blur_heads

    rng = np.random.default_rng(0)
    frame = rng.integers(0, 255, (200, 200, 3), dtype=np.uint8)
    original = frame.copy()
    person = Detection(class_id=0, label="person", confidence=0.9, box=(50, 20, 150, 180), track_id=1)
    bag = Detection(class_id=28, label="suitcase", confidence=0.9, box=(0, 0, 40, 40), track_id=2)
    out = blur_heads(frame, [person, bag])
    head = out[20:55, 50:150]
    assert len(np.unique(head.reshape(-1, 3), axis=0)) <= 36  # 6 x 6 blocks at most
    assert np.array_equal(out[60:, :], original[60:, :])  # body and below unchanged
    assert np.array_equal(out[0:20, 0:40], original[0:20, 0:40])  # luggage never masked


def _kps(points: dict[int, tuple[float, float]]) -> np.ndarray:
    kps = np.zeros((17, 3), dtype=np.float32)
    for i, (x, y) in points.items():
        kps[i] = (x, y, 0.9)
    return kps


def test_head_box_is_built_around_the_face_points():
    from cv.common.privacy import head_box

    # nose, eyes and ears around (300, 400); shoulders 200 px apart
    kps = _kps(
        {
            0: (300, 410),
            1: (285, 395),
            2: (315, 395),
            3: (265, 400),
            4: (335, 400),
            5: (200, 520),
            6: (400, 520),
        }
    )
    x1, y1, x2, y2 = head_box(kps, (640, 640))
    assert x1 < 265 and x2 > 335  # both ears inside
    assert y1 < 395 and y2 > 410  # eyes and nose inside
    assert y2 < 520  # stops above the shoulders


def test_no_face_points_gives_no_head():
    from cv.common.privacy import head_box

    assert head_box(_kps({5: (200, 520), 6: (400, 520)}), (640, 640)) is None


def test_found_head_replaces_the_box_top_fallback():
    from cv.common.privacy import blur_heads

    rng = np.random.default_rng(1)
    frame = rng.integers(0, 255, (300, 300, 3), dtype=np.uint8)
    original = frame.copy()
    # the box starts well above the head (a close-up person): the face is at y 120-180
    person = Detection(class_id=0, label="person", confidence=0.9, box=(50, 10, 250, 290), track_id=1)
    out = blur_heads(frame, [person], heads=[(110, 120, 190, 180)])
    assert np.array_equal(out[10:110, :], original[10:110, :])  # top of the box left alone
    assert len(np.unique(out[120:180, 110:190].reshape(-1, 3), axis=0)) <= 36  # the face is pixelated
