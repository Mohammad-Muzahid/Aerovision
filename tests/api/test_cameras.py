import json
import stat
import time
from pathlib import Path

import pytest

pytest.importorskip("cv2")  # the pipeline draws and encodes with OpenCV

from backend.config.settings import Settings
from backend.services.cameras import CameraManager
from tests.fakes import FakeDetector, FakeSource

PHONE = {"name": "Phone A", "kind": "stream", "target": "http://admin:secret@192.168.1.20:8080/video"}


def wait_live(client, cam_id, timeout=5.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        cam = client.get(f"/api/v1/cameras/{cam_id}").json()
        if cam["stats"] and cam["stats"]["state"] == "live":
            return cam
        time.sleep(0.05)
    raise AssertionError(f"camera never went live: {cam}")


def test_add_a_phone_camera_watch_it_go_live_and_remove_it(client):
    r = client.post("/api/v1/cameras", json=PHONE)
    assert r.status_code == 201
    cam = r.json()
    assert cam["target"] == "http://***@192.168.1.20:8080/video"  # the password never comes back
    live = wait_live(client, cam["id"])
    assert live["stats"]["counts"] == {"person": 1, "suitcase": 1}

    snap = client.get(f"/api/v1/cameras/{cam['id']}/snapshot")
    assert snap.status_code == 200
    assert snap.headers["content-type"] == "image/jpeg"
    assert snap.content[:2] == b"\xff\xd8"

    comps = {c["name"]: c for c in client.get("/api/v1/system/status").json()}
    assert comps["CV Pipeline"]["state"] == "healthy"
    assert comps["CV Pipeline"]["detail"] == "1 of 1 cameras live"

    assert client.delete(f"/api/v1/cameras/{cam['id']}").status_code == 204
    assert client.get(f"/api/v1/cameras/{cam['id']}").status_code == 404
    assert client.get("/api/v1/cameras").json() == []


def test_switching_a_camera_off_stops_its_pipeline_and_marks_the_cv_pipeline_degraded(client):
    cam = client.post("/api/v1/cameras", json={"name": "Mac", "kind": "webcam", "target": "0"}).json()
    wait_live(client, cam["id"])
    off = client.post(f"/api/v1/cameras/{cam['id']}/stop").json()
    assert off["enabled"] is False
    assert off["stats"] is None
    comps = {c["name"]: c for c in client.get("/api/v1/system/status").json()}
    assert comps["CV Pipeline"]["state"] == "degraded"
    assert client.get(f"/api/v1/cameras/{cam['id']}/snapshot").status_code == 503
    on = client.post(f"/api/v1/cameras/{cam['id']}/start").json()
    assert on["enabled"] is True
    wait_live(client, cam["id"])


@pytest.mark.parametrize(
    "body",
    [
        {"name": "Bad", "kind": "stream", "target": "192.168.1.20:8080"},
        {"name": "Bad", "kind": "webcam", "target": "front"},
        {"name": "", "kind": "webcam", "target": "0"},
        {"name": "Bad", "kind": "drone", "target": "0"},
    ],
)
def test_invalid_cameras_are_rejected(client, body):
    assert client.post("/api/v1/cameras", json=body).status_code == 422


def test_the_camera_limit_is_enforced(client, settings):
    for i in range(settings.max_cameras):
        assert client.post("/api/v1/cameras", json={**PHONE, "name": f"C{i}"}).status_code == 201
    r = client.post("/api/v1/cameras", json=PHONE)
    assert r.status_code == 409
    assert "At most" in r.json()["detail"]


def test_unknown_cameras_answer_404(client):
    for method, path in [
        ("get", ""),
        ("delete", ""),
        ("post", "/start"),
        ("post", "/stop"),
        ("get", "/stream"),
    ]:
        assert getattr(client, method)(f"/api/v1/cameras/cam-nope{path}").status_code == 404


def test_cameras_are_remembered_privately_and_restored_on_restart(client, settings: Settings):
    cam = client.post("/api/v1/cameras", json=PHONE).json()
    store = settings.camera_store
    mode = stat.S_IMODE(__import__("os").stat(store).st_mode)
    assert mode == 0o600  # the stored URL keeps its password, so only the owner can read the file
    assert json.loads(Path(store).read_text())[0]["target"] == PHONE["target"]

    restarted = CameraManager(settings, source_factory=FakeSource, detector_factory=FakeDetector)
    restarted.load()
    try:
        ((record, pipeline),) = restarted.list()
        assert record.id == cam["id"]
        assert pipeline is not None and pipeline.running
    finally:
        restarted.shutdown()


def test_a_corrupt_camera_store_starts_empty_instead_of_crashing(settings: Settings, tmp_path):
    Path(settings.camera_store).write_text("{not json")
    manager = CameraManager(settings, source_factory=FakeSource, detector_factory=FakeDetector)
    manager.load()
    assert manager.list() == []


def test_switching_off_and_removing_answer_immediately_even_while_the_camera_is_stalled(settings: Settings):
    from fastapi.testclient import TestClient

    from backend.main import create_app
    from tests.fakes import SlowSource

    manager = CameraManager(settings, source_factory=SlowSource, detector_factory=FakeDetector)
    with TestClient(create_app(settings, manager)) as client:
        cam = client.post("/api/v1/cameras", json=PHONE).json()
        time.sleep(0.2)
        start = time.monotonic()
        assert client.post(f"/api/v1/cameras/{cam['id']}/stop").json()["enabled"] is False
        assert client.post(f"/api/v1/cameras/{cam['id']}/start").json()["enabled"] is True
        assert client.delete(f"/api/v1/cameras/{cam['id']}").status_code == 204
        assert time.monotonic() - start < 0.5
