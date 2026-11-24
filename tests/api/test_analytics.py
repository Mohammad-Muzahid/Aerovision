def test_history_explains_when_no_database(client):
    body = client.get("/api/v1/analytics/history").json()
    assert body["available"] is False
    assert "make db" in body["reason"]


def test_status_reports_optional_components_honestly(client):
    status = {s["name"]: s for s in client.get("/api/v1/system/status").json()}
    assert status["Database"]["state"] == "not_configured"
    assert status["Redis"]["state"] == "not_configured"
    assert status["Kafka"]["state"] == "not_configured"


def test_unreachable_database_shows_down_but_api_runs(settings, cameras):
    from fastapi.testclient import TestClient

    from backend.main import create_app

    settings = settings.model_copy(update={"database_url": "postgresql+psycopg://127.0.0.1:1/none"})
    with TestClient(create_app(settings, cameras)) as c:
        status = {s["name"]: s for s in c.get("/api/v1/system/status").json()}
        assert status["Database"]["state"] == "down"
        assert c.get("/api/v1/analytics/history").json()["available"] is False
        assert c.get("/health").status_code == 200


def test_ai_endpoints_explain_when_switched_off(client):
    assert client.get("/api/v1/ai/status").json()["state"] == "off"
    r = client.post("/api/v1/ai/ask", json={"question": "hi"})
    assert r.status_code == 503
    assert client.get("/api/v1/ai/vlm").json() == []
