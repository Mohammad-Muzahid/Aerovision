"""Edge-cloud split: store-and-forward uplink, site ingest, and mutual TLS on a real listener."""

from __future__ import annotations

import os
import shutil
import socket
import ssl
import subprocess
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.config.settings import Environment, Settings
from backend.main import create_app
from backend.services.cameras import CameraManager
from backend.services.edge import EdgeAuthError, EdgeSite, MtlsListener, parse_tokens
from streaming.events import EventBus
from streaming.uplink import Uplink, tls_context
from tests.fakes import FakeDetector, FakeSource

REPO = Path(__file__).resolve().parents[2]
# with TLS 1.3 the client learns its certificate was refused only when the server closes the connection
REFUSED = (httpx.ConnectError, httpx.ReadError, httpx.RemoteProtocolError, ssl.SSLError)


def site_settings(tmp: Path, **extra: Any) -> Settings:
    return Settings(  # type: ignore[call-arg]
        environment=Environment.TEST, log_json=False, camera_store=str(tmp / "cameras.json"),
        reid_enabled=False, ai_enabled=False, auth_enabled=True, autostart_cameras=False,
        edge_tokens="gate-a=secret-a,gate-b=secret-b", _env_file=None, **extra,
    )  # fmt: skip


def site_app(tmp: Path, **extra: Any) -> tuple[TestClient, list[dict[str, Any]]]:
    settings = site_settings(tmp, **extra)
    app = create_app(
        settings, CameraManager(settings, source_factory=FakeSource, detector_factory=FakeDetector)
    )
    seen: list[dict[str, Any]] = []
    app.state.bus.subscribe(seen.append)
    return TestClient(app), seen


def alert(n: int) -> dict[str, Any]:
    return {
        "schema": 1, "topic": "alert", "action": "raised", "id": f"camera-offline:c{n}",
        "type": "camera_offline",
        "severity": "critical", "title": f"Camera {n} offline", "detail": "", "source_id": f"c{n}",
        "raised_at": "2026-11-27T08:00:00+00:00", "at": f"2026-11-27T08:00:{n:02d}+00:00",
    }  # fmt: skip


def test_site_checks_token_skips_resends_and_prefixes_alert_ids(tmp_path: Path) -> None:
    bus = EventBus()
    got: list[dict[str, Any]] = []
    bus.subscribe(got.append)
    site = EdgeSite(bus, parse_tokens("gate-a=secret-a"), tmp_path / "nodes.json")
    with pytest.raises(EdgeAuthError):
        site.ingest("gate-a", "wrong", [{"seq": 1, "event": alert(1)}])
    with pytest.raises(EdgeAuthError):
        site.ingest("gate-x", "secret-a", [{"seq": 1, "event": alert(1)}])
    assert (
        site.ingest("gate-a", "secret-a", [{"seq": 1, "event": alert(1)}, {"seq": 2, "event": alert(2)}]) == 2
    )
    assert (
        site.ingest("gate-a", "secret-a", [{"seq": 2, "event": alert(2)}, {"seq": 3, "event": alert(3)}]) == 3
    )
    assert [e["id"] for e in got] == [
        "gate-a/camera-offline:c1",
        "gate-a/camera-offline:c2",
        "gate-a/camera-offline:c3",
    ]
    assert all(e["node"] == "gate-a" for e in got)
    assert got[0]["at"] == "2026-11-27T08:00:01+00:00"  # the edge's time, not the site's
    # wrong shapes are consumed (else resent forever) but not delivered
    assert (
        site.ingest("gate-a", "secret-a", [{"seq": 4, "event": {"topic": "alert"}}, {"seq": 5, "event": "x"}])
        == 5
    )
    assert len(got) == 3
    # a restarted site remembers where each node was
    again = EdgeSite(bus, parse_tokens("gate-a=secret-a"), tmp_path / "nodes.json")
    assert again.ingest("gate-a", "secret-a", [{"seq": 5, "event": alert(5)}]) == 5
    assert len(got) == 3
    assert again.nodes()[0].rejected == 2


class Flaky(httpx.BaseTransport):
    """Fails while ``down``; with ``lose_reply`` the site stores the batch but the answer never arrives."""

    def __init__(self, inner: httpx.BaseTransport) -> None:
        self.inner, self.down, self.lose_reply = inner, False, False

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        if self.down:
            raise httpx.ConnectError("site unreachable")
        response = self.inner.handle_request(request)
        content = response.read()
        if self.lose_reply:
            raise httpx.ReadTimeout("reply lost")
        return httpx.Response(response.status_code, headers=response.headers, content=content)


def test_uplink_buffers_through_an_outage_and_replays_in_order(tmp_path: Path) -> None:
    site, seen = site_app(tmp_path / "site")
    with site:
        flaky = Flaky(site._transport)  # the TestClient's in-process transport
        client = httpx.Client(transport=flaky, base_url="http://testserver")
        up = Uplink("http://testserver", "gate-a", "secret-a", tmp_path / "edge" / "outbox.db", client=client)
        flaky.down = True
        for n in range(1, 6):
            up.on_event(alert(n))
        with pytest.raises(httpx.ConnectError):
            up.flush_once()
        assert up.status().backlog == 5
        flaky.down, flaky.lose_reply = False, True
        with pytest.raises(httpx.ReadTimeout):
            up.flush_once()  # stored at the site, but the edge does not know
        assert up.status().backlog == 5
        flaky.lose_reply = False
        assert up.flush_once() == 5  # resent; the site skips what it already has
        assert up.status().backlog == 0
        alerts = [e for e in seen if e["topic"] == "alert"]
        assert [e["id"] for e in alerts] == [f"gate-a/camera-offline:c{n}" for n in range(1, 6)]
        status = site.get("/api/v1/edge")
        assert status.status_code == 401  # the status page needs a signed-in user; ingest uses the token


def test_uplink_ignores_events_from_other_nodes_and_drops_oldest_when_full(tmp_path: Path) -> None:
    up = Uplink("http://unused", "gate-a", "t", tmp_path / "o.db", max_rows=3, client=httpx.Client())
    up.on_event({**alert(1), "node": "gate-b"})  # came from another node: never forwarded again
    up.on_event({"topic": "incident", "at": "x"})  # the site opens its own incidents
    for n in range(1, 6):
        up.on_event(alert(n))
    s = up.status()
    assert (s.backlog, s.dropped) == (3, 2)


def test_ingest_through_the_api_and_bad_token(tmp_path: Path) -> None:
    site, seen = site_app(tmp_path)
    with site:
        batch = {"node": "gate-b", "events": [{"seq": 1, "event": alert(1)}]}
        ok = site.post("/api/v1/edge/ingest", json=batch, headers={"Authorization": "Bearer secret-b"})
        assert ok.status_code == 200, ok.text
        assert ok.json() == {"accepted_through": 1}
        bad = site.post("/api/v1/edge/ingest", json={"node": "gate-b", "events": []},
                        headers={"Authorization": "Bearer secret-a"})  # fmt: skip
        assert bad.status_code == 401
        assert [e["node"] for e in seen if e["topic"] == "alert"] == ["gate-b"]
        assert site.app.state.incidents.list()[0].title == "Camera 1 offline"  # type: ignore[attr-defined]


# ── mutual TLS, on a real socket ─────────────────────────────────────────────────────────────────────
needs_openssl = pytest.mark.skipif(shutil.which("openssl") is None, reason="openssl not installed")


def pki(directory: Path, *nodes: str) -> Path:
    env = {**os.environ, "PKI_DIR": str(directory)}
    script = str(REPO / "scripts" / "mtls.sh")
    for args in (["site"], *(["node", n] for n in nodes)):
        subprocess.run([script, *args], check=True, env=env, capture_output=True)  # noqa: S603
    return directory


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@needs_openssl
def test_mtls_listener_requires_a_client_certificate_from_the_site_ca(tmp_path: Path) -> None:
    ours = pki(tmp_path / "pki", "gate-a")
    other = pki(tmp_path / "other", "gate-a")  # a different CA issuing the same node name
    bus = EventBus()
    got: list[dict[str, Any]] = []
    bus.subscribe(got.append)
    site = EdgeSite(bus, parse_tokens("gate-a=secret-a"), tmp_path / "nodes.json", mtls=True)
    port = free_port()
    listener = MtlsListener(
        site, "127.0.0.1", port, str(ours / "site.crt"), str(ours / "site.key"), str(ours / "ca.crt")
    )
    listener.start()
    assert listener.started()
    url = f"https://127.0.0.1:{port}/api/v1/edge/ingest"
    body = {"node": "gate-a", "events": [{"seq": 1, "event": alert(1)}]}
    auth = {"Authorization": "Bearer secret-a"}
    try:
        cert = (str(ours / "node-gate-a.crt"), str(ours / "node-gate-a.key"))
        with httpx.Client(verify=tls_context(str(ours / "ca.crt"), *cert)) as c:
            r = c.post(url, json=body, headers=auth)
        assert r.status_code == 200, r.text
        assert site.nodes()[0].via_mtls
        with (
            httpx.Client(verify=tls_context(str(ours / "ca.crt"))) as c,
            pytest.raises(REFUSED),
        ):
            c.post(url, json=body, headers=auth).raise_for_status()  # no client certificate
        foreign = (str(other / "node-gate-a.crt"), str(other / "node-gate-a.key"))
        with (
            httpx.Client(verify=tls_context(str(ours / "ca.crt"), *foreign)) as c,
            pytest.raises(REFUSED),
        ):
            c.post(url, json=body, headers=auth).raise_for_status()  # certificate from another CA
        with (
            httpx.Client(verify=tls_context(str(other / "ca.crt"), *cert)) as c,
            pytest.raises(httpx.ConnectError),
        ):
            c.post(url, json=body, headers=auth)  # the node refuses a site it cannot verify
        assert len(got) == 1
    finally:
        listener.stop()


def test_main_port_refuses_ingest_when_mtls_is_on(tmp_path: Path) -> None:
    site, _ = site_app(
        tmp_path, edge_mtls_port=free_port(), edge_mtls_cert="missing", edge_mtls_key="missing"
    )
    site.app.state.edge.mtls = True  # type: ignore[attr-defined]  # listener not started: certs are fake here
    r = site.post(
        "/api/v1/edge/ingest",
        json={"node": "gate-a", "events": []},
        headers={"Authorization": "Bearer secret-a"},
    )
    assert r.status_code == 403


def test_metrics_token_and_platform_gauges(tmp_path: Path) -> None:
    site, _ = site_app(tmp_path, metrics_token="scrape-me")  # noqa: S106  test value
    with site:
        assert site.get("/metrics").status_code == 401
        assert site.get("/metrics", headers={"Authorization": "Bearer nope"}).status_code == 401
        r = site.get("/metrics", headers={"Authorization": "Bearer scrape-me"})
        assert r.status_code == 200
        site.post("/api/v1/edge/ingest", json={"node": "gate-a", "events": [{"seq": 1, "event": alert(1)}]},
                  headers={"Authorization": "Bearer secret-a"})  # fmt: skip
        text = site.get("/metrics", headers={"Authorization": "Bearer scrape-me"}).text
        assert "aerovision_http_requests_total" in text
        assert 'aerovision_edge_node_last_seen_seconds{node="gate-a"}' in text
