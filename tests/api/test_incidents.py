def test_manual_incident_lifecycle(client):
    r = client.post(
        "/api/v1/incidents", json={"title": "Queue blocking exit", "severity": "high", "zone_id": "z1"}
    )
    assert r.status_code == 201
    inc = r.json()
    assert inc["status"] == "open" and inc["evidence"] == {"zone": "z1"} and inc["id"].startswith("INC-")
    iid = inc["id"]
    assert (
        client.post(f"/api/v1/incidents/{iid}/assign", json={"owner": "Duty manager"}).json()["owner"]
        == "Duty manager"
    )
    assert (
        client.post(f"/api/v1/incidents/{iid}/status", json={"status": "acknowledged"}).json()["status"]
        == "acknowledged"
    )
    r = client.post(f"/api/v1/incidents/{iid}/status", json={"status": "resolved"})
    assert r.status_code == 409 and "root cause" in r.json()["detail"]
    r = client.post(
        f"/api/v1/incidents/{iid}/status", json={"status": "resolved", "root_cause": "Desk 3 closed early"}
    )
    assert r.json()["root_cause"] == "Desk 3 closed early"
    assert (
        client.post(f"/api/v1/incidents/{iid}/status", json={"status": "closed"}).json()["status"] == "closed"
    )
    assert client.post(f"/api/v1/incidents/{iid}/notes", json={"text": "late"}).status_code == 409
    body = client.get("/api/v1/incidents").json()
    assert body["counts"]["active"] == 0 and body["counts"]["total"] == 1
    assert [e["action"] for e in body["incidents"][0]["timeline"]][:2] == ["opened", "assigned"]


def test_alerts_open_one_incident_and_add_to_its_timeline(client):
    bus = client.app.state.bus
    alert = {
        "id": "zone_over:z9",
        "type": "zone_over_capacity",
        "severity": "critical",
        "title": "Gate is over capacity",
        "detail": "12 people, capacity 10",
        "source_id": "z9",
        "raised_at": "2026-11-24T10:00:00+00:00",
    }
    bus.publish("alert", {"action": "raised", **alert, "cleared_at": None})
    bus.publish("alert", {"action": "cleared", **alert, "cleared_at": "2026-11-24T10:01:00+00:00"})
    bus.publish("alert", {"action": "raised", **alert, "cleared_at": None})
    [inc] = client.get("/api/v1/incidents").json()["incidents"]
    assert inc["severity"] == "critical" and inc["source"] == "alert" and inc["evidence"] == {"zone": "z9"}
    assert [e["action"] for e in inc["timeline"]] == ["opened", "alert cleared", "alert raised again"]


def test_incidents_survive_a_restart(client, settings, cameras):
    from fastapi.testclient import TestClient

    from backend.main import create_app

    client.post("/api/v1/incidents", json={"title": "Lift out of order"})
    with TestClient(create_app(settings, cameras)) as c2:
        assert c2.get("/api/v1/incidents").json()["incidents"][0]["title"] == "Lift out of order"


def test_security_overview_lists_checks_and_data(client):
    body = client.get("/api/v1/security/overview").json()
    names = {c["name"] for c in body["checks"]}
    assert {"Sign-in required", "Faces pixelated in video", "Encrypted transport (TLS)"} <= names
    assert "Video or images" in body["never_stored"]
