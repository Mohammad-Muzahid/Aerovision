def test_health_reports_ok(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["service"] == "AeroVision 3D"


def test_ready_when_nothing_is_down(client):
    r = client.get("/ready")
    assert r.status_code == 200
    body = r.json()
    assert body["ready"] is True
    names = {c["name"] for c in body["components"]}
    assert {"API", "CV Pipeline", "Database", "Redis", "Kafka", "AI Agent"} <= names


def test_unbuilt_components_are_never_reported_healthy(client):
    comps = {c["name"]: c for c in client.get("/api/v1/system/status").json()}
    assert comps["API"]["state"] == "healthy"
    for name in ("Database", "Redis", "Kafka", "AI Agent"):
        assert comps[name]["state"] == "not_configured"
        assert comps[name]["phase"]
    # built in Phase 1, but with no camera added there is nothing to be healthy about
    assert comps["CV Pipeline"]["state"] == "not_configured"
    assert comps["CV Pipeline"]["detail"] == "No cameras added yet"


def test_metrics_exposes_prometheus_text(client):
    client.get("/health")
    r = client.get("/metrics")
    assert r.status_code == 200
    assert "aerovision_http_requests_total" in r.text


def test_security_headers_and_request_id(client):
    r = client.get("/health", headers={"X-Request-ID": "abc123"})
    assert r.headers["X-Request-ID"] == "abc123"
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["X-Frame-Options"] == "DENY"


def test_hardware_endpoint_shape(client):
    body = client.get("/api/v1/system/hardware").json()
    assert body["best_device"] in {"cpu", "mps", "cuda"}
    assert body["selected_backend"] == "auto"
    if not body["torch_installed"]:
        assert body["mps_available"] is False


def test_metrics_label_routes_by_full_template(client):
    client.get("/api/v1/system/status")
    text = client.get("/metrics").text
    assert 'route="/api/v1/system/status"' in text
