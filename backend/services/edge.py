"""Site side of the edge-cloud split: accepts events from edge nodes and feeds them into the site's bus.

Each edge node (``streaming.uplink.Uplink``) posts numbered batches. The site checks the node's token, skips
anything at or below the last sequence it stored for that node (a resent batch), validates each event's shape
and re-delivers it on the site bus with ``node`` added and its original time kept. From there the existing
subscribers do the rest: PostgreSQL history (Analytics), incidents from alerts, Redis/Kafka.

Alert ids are prefixed with the node ("terminal-1/camera-offline:cam-2") so two nodes never share one.

The last sequence and counters per node are kept in ``edge_nodes.json`` so a site restart does not accept a
replayed batch twice.

Mutual TLS: when ``AEROVISION_EDGE_MTLS_PORT`` is set, ``serve_mtls`` runs a second HTTPS listener in this
process that only completes the TLS handshake for clients holding a certificate from the site's CA, and the
ingest route on the main port is closed. The token is still checked, so a node needs both.
"""

from __future__ import annotations

import hmac
import json
import logging
import ssl
import threading
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError

from streaming.events import EventBus

log = logging.getLogger("aerovision.edge")

MAX_EVENTS = 500  # per request


class _Alert(BaseModel):
    topic: Literal["alert"]
    action: Literal["raised", "cleared"]
    id: str
    at: str


class _Zone(BaseModel):
    zone_id: str
    name: str
    camera_id: str
    people: int | None = None
    capacity: int | None = None


class _Occupancy(BaseModel):
    topic: Literal["occupancy"]
    at: str
    zones: list[_Zone] = Field(max_length=500)


class _CameraState(BaseModel):
    topic: Literal["camera_state"]
    at: str
    camera_id: str
    state: str


class _Handover(BaseModel):
    topic: Literal["reid_handover"]
    at: str
    from_camera: str
    to_camera: str


_SHAPES: dict[str, type[BaseModel]] = {
    "alert": _Alert, "occupancy": _Occupancy, "camera_state": _CameraState, "reid_handover": _Handover,
}  # fmt: skip


class EdgeAuthError(PermissionError):
    pass


@dataclass
class NodeState:
    node: str
    last_seq: int = 0
    events: int = 0
    rejected: int = 0  # events with a wrong shape or topic
    last_seen: float | None = None
    via_mtls: bool = False


def parse_tokens(raw: str) -> dict[str, str]:
    """``node-a=token1,node-b=token2`` → {node: token}. Empty tokens are ignored."""
    out: dict[str, str] = {}
    for part in raw.split(","):
        node, _, token = part.strip().partition("=")
        if node and token:
            out[node.strip()] = token.strip()
    return out


class EdgeSite:
    def __init__(self, bus: EventBus, tokens: dict[str, str], store: Path, mtls: bool = False) -> None:
        self._bus = bus
        self._tokens = tokens
        self._store = store
        self.mtls = mtls  # ingest only on the mTLS listener
        self._lock = threading.Lock()
        self._nodes: dict[str, NodeState] = {}
        self._load()

    @property
    def enabled(self) -> bool:
        return bool(self._tokens)

    def nodes(self) -> list[NodeState]:
        with self._lock:
            return [NodeState(**asdict(n)) for n in sorted(self._nodes.values(), key=lambda n: n.node)]

    def ingest(self, node: str, token: str, events: list[dict[str, Any]], via_mtls: bool = False) -> int:
        """Stores new events from ``node``; returns the last sequence now stored (the uplink's ack)."""
        expected = self._tokens.get(node)
        if expected is None or not hmac.compare_digest(expected.encode(), token.encode()):
            raise EdgeAuthError("Unknown node or wrong token")
        with self._lock:
            state = self._nodes.setdefault(node, NodeState(node))
            last = state.last_seq
            fresh = sorted((e for e in events if int(e.get("seq", 0)) > last), key=lambda e: int(e["seq"]))
            for item in fresh:
                event = item.get("event")
                if not self._valid(event):
                    state.rejected += 1
                else:
                    assert isinstance(event, dict)  # noqa: S101  checked by _valid
                    out = {**event, "node": node}
                    if out["topic"] == "alert":
                        out["id"] = f"{node}/{out['id']}"
                    self._bus.ingest(out)
                    state.events += 1
                last = int(
                    item["seq"]
                )  # a rejected event is still consumed, or the node would resend it forever
            state.last_seq = last
            state.last_seen = time.time()
            state.via_mtls = via_mtls
            self._save()
        return last

    @staticmethod
    def _valid(event: Any) -> bool:
        if not isinstance(event, dict) or event.get("topic") not in _SHAPES:
            return False
        try:
            _SHAPES[event["topic"]].model_validate(event)
        except ValidationError:
            return False
        return True

    def _load(self) -> None:
        try:
            for row in json.loads(self._store.read_text()):
                self._nodes[row["node"]] = NodeState(**row)
        except FileNotFoundError:
            return
        except (OSError, ValueError, TypeError, KeyError) as exc:
            log.error("edge node state ignored", extra={"path": str(self._store), "error": str(exc)})

    def _save(self) -> None:  # caller holds the lock
        tmp = self._store.with_suffix(".tmp")
        tmp.write_text(json.dumps([asdict(n) for n in self._nodes.values()]))
        tmp.replace(self._store)


def mtls_context(cert: str, key: str, ca: str) -> ssl.SSLContext:
    """Server TLS that requires a client certificate signed by ``ca``."""
    ctx = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH, cafile=ca)
    ctx.load_cert_chain(cert, key)
    ctx.verify_mode = ssl.CERT_REQUIRED
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    return ctx


class MtlsListener:
    """A second HTTPS port, in this process, for edge ingest only; client certificates required."""

    def __init__(self, site: EdgeSite, host: str, port: int, cert: str, key: str, ca: str) -> None:
        import uvicorn  # noqa: PLC0415
        from fastapi import FastAPI  # noqa: PLC0415

        from backend.api.v1.edge import ingest_route  # noqa: PLC0415

        app = FastAPI(title="AeroVision 3D edge ingest", docs_url=None, redoc_url=None, openapi_url=None)
        app.state.edge = site
        app.state.edge_via_mtls = True
        app.add_api_route("/api/v1/edge/ingest", ingest_route, methods=["POST"])
        config = uvicorn.Config(
            app, host=host, port=port, ssl_certfile=cert, ssl_keyfile=key, ssl_ca_certs=ca,
            ssl_cert_reqs=ssl.CERT_REQUIRED, log_level="warning", access_log=False, lifespan="off",
        )  # fmt: skip
        self._server = uvicorn.Server(config)
        self._thread: threading.Thread | None = None
        self.port = port

    def start(self) -> None:
        self._thread = threading.Thread(target=self._server.run, name="edge-mtls", daemon=True)
        self._thread.start()

    def started(self, timeout: float = 5.0) -> bool:
        end = time.monotonic() + timeout
        while time.monotonic() < end and not self._server.started:
            time.sleep(0.02)
        return bool(self._server.started)

    def stop(self) -> None:
        self._server.should_exit = True
        if self._thread is not None:
            self._thread.join(5.0)
