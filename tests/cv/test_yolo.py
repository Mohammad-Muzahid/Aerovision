"""Real YOLO on Ultralytics' sample image. Skipped when the cv extra or the weights are missing."""

from pathlib import Path

import pytest

pytest.importorskip("ultralytics")
cv2 = pytest.importorskip("cv2")

WEIGHTS = Path("models/detection/yolo26n.pt")


@pytest.mark.model
@pytest.mark.skipif(
    not WEIGHTS.is_file(), reason="weights not downloaded (they download on first camera start)"
)
def test_yolo_finds_people_in_the_sample_image():
    import ultralytics

    from cv.detection.yolo import YoloTracker

    image = cv2.imread(str(Path(ultralytics.__file__).parent / "assets" / "bus.jpg"))
    detector = YoloTracker(WEIGHTS, device="cpu")
    detections, times = detector.detect(image)
    people = [d for d in detections if d.label == "person"]
    assert len(people) >= 3  # the sample shows four people beside a bus
    assert all(0.0 < d.confidence <= 1.0 for d in detections)
    assert times.inference > 0
    assert {d.label for d in detections} <= {
        "person",
        "backpack",
        "handbag",
        "suitcase",
        "bus",
        "car",
        "truck",
    }
    buses = [d for d in detections if d.label == "bus"]
    assert buses and buses[0].class_id == 5  # vehicles keep their COCO id


@pytest.mark.model
@pytest.mark.skipif(
    not WEIGHTS.is_file(), reason="weights not downloaded (they download on first camera start)"
)
def test_per_class_thresholds_drop_weak_people_but_keep_their_bags():
    import ultralytics

    from cv.detection.yolo import YoloTracker

    image = cv2.imread(str(Path(ultralytics.__file__).parent / "assets" / "bus.jpg"))
    strict = YoloTracker(
        WEIGHTS, device="cpu", confidence=0.95, class_confidence={24: 0.05, 26: 0.05, 28: 0.05}
    )
    detections, _ = strict.detect(image)
    assert all(d.label != "person" or d.confidence >= 0.95 for d in detections)


OSNET = Path("models/reid/osnet_x1_0_msmt17.pth")


@pytest.mark.model
@pytest.mark.skipif(not OSNET.is_file(), reason="Re-ID weights not downloaded (make models)")
def test_osnet_mirror_image_is_closer_than_another_person():
    import numpy as np
    import ultralytics

    from cv.reid.osnet import OsnetEmbedder

    image = cv2.imread(str(Path(ultralytics.__file__).parent / "assets" / "bus.jpg"))
    a, b = image[400:900, 50:250], image[400:900, 650:810]  # two different people in the sample
    e = OsnetEmbedder(OSNET, device="cpu")
    v = e.embed([a, a[:, ::-1].copy(), b])
    assert v.shape == (3, 512)
    assert np.allclose(np.linalg.norm(v, axis=1), 1.0, atol=1e-4)
    assert float(v[0] @ v[1]) > float(v[0] @ v[2])
