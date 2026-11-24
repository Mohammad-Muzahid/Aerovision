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
