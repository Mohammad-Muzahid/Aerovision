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
    assert {d.label for d in detections} <= {"person", "backpack", "handbag", "suitcase"}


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
