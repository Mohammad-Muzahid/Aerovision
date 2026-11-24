import time

from fastapi.testclient import TestClient

from backend.main import create_app
from backend.services.cameras import CameraManager
from tests.fakes import FakeDetector, FakeSource
from tests.unit.test_reid_service import FakeEmbedder


def test_reid_reports_off_when_disabled(client):
    body = client.get("/api/v1/reid").json()
    assert body["enabled"] is False
    assert body["state"] == "off"
    assert body["identities"] == []


def test_reid_runs_with_a_camera(settings):
    settings = settings.model_copy(update={"reid_enabled": True})
    manager = CameraManager(settings, FakeSource, FakeDetector, embedder_factory=FakeEmbedder)
    with TestClient(create_app(settings, manager)) as c:
        end = time.time() + 3
        while time.time() < end and c.get("/api/v1/reid").json()["state"] != "running":
            time.sleep(0.05)
        body = c.get("/api/v1/reid").json()
        assert body["enabled"] is True
        assert body["state"] == "running"
        assert body["device"] == "cpu"
        assert body["threshold"] == settings.reid_threshold
