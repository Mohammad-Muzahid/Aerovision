"""Phase 10: the platform keeps working, or fails safe, when parts of it break."""

import json
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.main import create_app
from backend.services.cameras import CameraManager
from tests.fakes import FakeDetector, FakeSource


def test_damaged_data_files_are_moved_aside_and_the_api_starts(settings, tmp_path):
    for name in ("cameras.json", "zones.json", "calibration.json", "incidents.json"):
        (tmp_path / name).write_text("{ not json")
    (tmp_path / "settings.json").write_text('{"detection_confidence": 7}')  # valid JSON, invalid value
    cameras = CameraManager(settings, FakeSource, FakeDetector)
    with TestClient(create_app(settings, cameras)) as c:
        assert c.get("/health").status_code == 200
        assert c.get("/api/v1/cameras").json() == []
        assert c.get("/api/v1/incidents").json()["incidents"] == []
        assert (
            c.get("/api/v1/settings").json()["values"]["detection_confidence"]
            == settings.detection_confidence
        )
        # saving works again and does not destroy the damaged originals
        assert c.post("/api/v1/incidents", json={"title": "After recovery"}).status_code == 201
    kept = sorted(p.name.split(".corrupt-")[0] for p in tmp_path.glob("*.corrupt-*"))
    assert kept == ["calibration.json", "cameras.json", "incidents.json", "zones.json"]


def test_a_damaged_users_file_stops_start_up_instead_of_opening_setup(settings, cameras, tmp_path):
    (tmp_path / "users.json").write_text("[]")
    s = settings.model_copy(update={"auth_enabled": True})
    with pytest.raises(RuntimeError, match=r"users\.json is unreadable"):
        create_app(s, cameras)


def test_model_server_down_is_reported_and_answers_503(settings, cameras):
    from ai.llm import OllamaClient

    s = settings.model_copy(update={"ai_enabled": True, "ollama_url": "http://127.0.0.1:1"})
    with TestClient(create_app(s, cameras)) as c:
        end = time.time() + 5
        while time.time() < end and c.get("/api/v1/ai/status").json()["state"] == "starting":
            time.sleep(0.05)
        status = c.get("/api/v1/ai/status").json()
        assert status["state"] == "unavailable" and "ollama serve" in status["problem"]
        r = c.post("/api/v1/ai/ask", json={"question": "Any alerts?"})
        assert r.status_code == 503 and "ollama serve" in r.json()["detail"]
        comps = {x["name"]: x for x in c.get("/api/v1/system/status").json()}
        assert comps["AI Assistant"]["state"] == "down"
        assert c.get("/api/v1/cameras").status_code == 200  # the rest of the platform is unaffected
    assert isinstance(c.app.state.copilot.llm, OllamaClient)


def test_a_camera_that_dies_raises_an_alert_and_an_incident_then_recovers(settings):
    from backend.services.monitor import Monitor
    from streaming.events import EventBus
    from tests.fakes import FakeSource as Source

    class Flaky(Source):
        dead = False

        def open(self):
            if Flaky.dead:
                raise OSError("connection refused")
            super().open()

        def read(self):
            if Flaky.dead:
                raise OSError("stream stopped")
            return super().read()

    manager = CameraManager(settings, Flaky, FakeDetector)
    bus = EventBus()
    from backend.services.incidents import IncidentStore

    settings_path = Path(settings.camera_store).with_name("inc.json")
    incidents = IncidentStore(settings_path, bus)
    bus.subscribe(incidents.on_event)
    monitor = Monitor(manager, camera_offline_after=0.5, clear_after=0.2, bus=bus)
    from video.sources.base import SourceKind, SourceSpec

    cam = manager.add("Gate", SourceSpec(SourceKind.WEBCAM, "0"))
    try:
        _wait(lambda: manager.get(cam.id)[1].stats().state == "live")
        Flaky.dead = True
        _wait(lambda: manager.get(cam.id)[1].stats().state == "reconnecting")
        _wait(lambda: (monitor.tick(), bool(monitor.alerts()[0]))[1], timeout=5)
        assert monitor.alerts()[0][0].type == "camera_offline"
        [inc] = incidents.list()
        assert inc.source == "alert" and inc.evidence == {"camera": cam.id}
        Flaky.dead = False
        _wait(lambda: manager.get(cam.id)[1].stats().state == "live", timeout=15)
        _wait(lambda: (monitor.tick(), not monitor.alerts()[0])[1], timeout=5)
        assert "alert cleared" in [e.action for e in incidents.get(inc.id).timeline]
    finally:
        Flaky.dead = False
        manager.shutdown()
    assert settings_path.is_file()


def _wait(cond, timeout=8.0):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return
        time.sleep(0.05)
    raise AssertionError("condition not met in time")


@pytest.mark.integration
def test_database_outage_drops_events_without_stopping_then_resumes():
    from sqlalchemy import create_engine

    from backend.repositories.history import HistoryStore, metadata
    from tests.integration.test_history import URL

    store = HistoryStore(URL)
    if store.check():
        pytest.skip("PostgreSQL not reachable")
    metadata.drop_all(store.engine)
    store.start()
    good = store.engine
    try:
        store.engine = create_engine(
            "postgresql+psycopg://127.0.0.1:1/none", connect_args={"connect_timeout": 1}
        )
        store.on_event(
            {"topic": "camera_state", "at": "2026-11-24T10:00:00+00:00", "camera_id": "c", "state": "live"}
        )
        _wait(lambda: store.dropped == 1, timeout=10)
        assert store.check() is not None
        store.engine = good
        store.on_event(
            {"topic": "camera_state", "at": "2026-11-24T10:00:01+00:00", "camera_id": "c", "state": "live"}
        )
        store.flush()
        _wait(lambda: store.written == 1)
        assert store.counts()["camera_states"] == 1
    finally:
        store.engine = good
        store.stop()


def test_audit_log_survives_restarts_and_is_append_only(settings, cameras, tmp_path):
    with TestClient(create_app(settings, cameras)) as c:
        c.put("/api/v1/settings", json={"clear_after": 7})
    with TestClient(create_app(settings, cameras)) as c:
        c.put("/api/v1/settings", json={"clear_after": 8})
    lines = [json.loads(x) for x in (tmp_path / "audit.log").read_text().splitlines()]
    assert [x["action"] for x in lines if x["action"] == "settings.update"] == ["settings.update"] * 2
