import json


def test_read_settings_shows_values_options_and_fixed(client, settings, monkeypatch):
    # model files are not in git: list a fake one so the test does not depend on `make models`
    from backend.api.v1 import settings as api

    monkeypatch.setattr(api, "available_models", lambda: ["models/detection/yolo26s.pt"])
    body = client.get("/api/v1/settings").json()
    assert body["values"]["detection_confidence"] == settings.detection_confidence
    assert body["values"]["camera_offline_after"] == 10.0
    assert "models/detection/yolo26s.pt" in body["options"]["model_weights"]
    assert body["fixed"]["database"] == "not configured"


def test_update_applies_live_and_persists(client, tmp_path):
    r = client.put(
        "/api/v1/settings", json={"camera_offline_after": 20, "reid_threshold": 0.7, "timezone": "UTC"}
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert sorted(body["changed"]) == ["camera_offline_after", "reid_threshold", "timezone"]
    assert body["cameras_restarted"] is False
    assert client.app.state.monitor._offline_after == 20
    saved = tmp_path / "settings.json"
    assert json.loads(saved.read_text())["timezone"] == "UTC"
    assert oct(saved.stat().st_mode & 0o777) == "0o600"


def test_detection_change_restarts_cameras(client):
    r = client.put("/api/v1/settings", json={"detection_confidence": 0.5})
    assert r.json()["cameras_restarted"] is True


def test_invalid_values_are_refused_with_a_reason(client):
    for bad, word in [
        ({"detection_confidence": 2}, "detection_confidence"),
        ({"model_weights": "../../etc/passwd"}, "model_weights"),
        ({"timezone": "Mars/Olympus"}, "time zone"),
        ({"ai_chat_model": "rm -rf /"}, "ai_chat_model"),
        ({"detection_image_size": 333}, "detection_image_size"),
    ]:
        r = client.put("/api/v1/settings", json=bad)
        assert r.status_code == 422, bad
        assert word in r.json()["detail"]


def test_saved_settings_are_reapplied_on_start(settings, cameras, tmp_path):
    from fastapi.testclient import TestClient

    from backend.main import create_app

    (tmp_path / "settings.json").write_text(json.dumps({"over_capacity_after": 42}))
    with TestClient(create_app(settings, cameras)) as c:
        assert c.get("/api/v1/settings").json()["values"]["over_capacity_after"] == 42


def test_settings_change_without_the_model_file(client, monkeypatch):
    """A fresh install has no model files yet: other settings still save, a missing NEW model is refused."""
    from backend.services import runtime_settings

    monkeypatch.setattr(runtime_settings, "available_models", lambda: [])
    assert client.put("/api/v1/settings", json={"clear_after": 9}).status_code == 200
    r = client.put("/api/v1/settings", json={"model_weights": "models/detection/other.pt"})
    assert r.status_code == 422
    assert "model_weights" in r.json()["detail"]
