import time

import numpy as np

from cv.detection.types import Detection
from cv.reid.registry import IdentityRegistry
from cv.reid.service import ReidService


class FakeEmbedder:
    device = "cpu"

    def embed(self, crops):
        # colour of the crop decides the "person": same colour, same vector
        out = []
        for c in crops:
            v = np.zeros(512, dtype=np.float32)
            v[int(c[..., 0].mean()) % 512] = 1.0
            out.append(v)
        return np.stack(out)


def person(tid: int, box=(100, 100, 160, 300), conf=0.9):
    return Detection(class_id=0, label="person", confidence=conf, box=box, track_id=tid)


def wait_for(cond, timeout=3.0):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.02)
    return False


def test_service_links_the_same_look_across_cameras():
    svc = ReidService(FakeEmbedder, IdentityRegistry(threshold=0.9), sample_seconds=0.0)
    svc.start()
    assert wait_for(lambda: svc.status().state == "running")
    frame = np.full((480, 640, 3), 42, dtype=np.uint8)
    for k in range(4):
        svc.submit("a", frame, [person(1)], now=k)
        svc.submit("b", frame, [person(8)], now=k)
    assert wait_for(lambda: svc.labels("a") and svc.labels("b"))
    assert svc.labels("a")[1] == svc.labels("b")[8]
    svc.stop()
    assert svc.status().state == "off"


def test_service_skips_small_weak_and_cut_off_people():
    svc = ReidService(FakeEmbedder, IdentityRegistry(), sample_seconds=0.0)
    svc.start()
    assert wait_for(lambda: svc.status().state == "running")
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    svc.submit(
        "a", frame, [person(1, box=(10, 10, 30, 40)), person(2, conf=0.3), person(3, box=(0, 50, 80, 300))], 0
    )
    time.sleep(0.2)
    assert svc.status().embedded == 0
    svc.stop()


def test_service_reports_a_model_that_fails_to_load():
    def broken():
        raise FileNotFoundError("no weights")

    svc = ReidService(broken, IdentityRegistry())
    svc.start()
    assert wait_for(lambda: svc.status().state == "failed")
    assert "no weights" in (svc.status().error or "")
    svc.stop()
