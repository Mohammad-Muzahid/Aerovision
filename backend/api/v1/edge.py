"""Edge-cloud: event ingest from edge nodes (site role) and the state of the link (both roles)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, Field

from backend.services.edge import MAX_EVENTS, EdgeAuthError, EdgeSite
from streaming.uplink import Uplink

router = APIRouter(tags=["edge"])


class IngestItem(BaseModel):
    seq: int = Field(ge=1)
    event: dict[str, Any]


class IngestIn(BaseModel):
    node: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9._-]+$")
    events: list[IngestItem] = Field(max_length=MAX_EVENTS)


class IngestOut(BaseModel):
    accepted_through: int


class NodeOut(BaseModel):
    node: str
    last_seq: int
    events: int
    rejected: int
    last_seen: datetime | None
    via_mtls: bool


class UplinkOut(BaseModel):
    site_url: str
    node_id: str
    connected: bool
    mtls: bool
    backlog: int
    sent: int
    dropped: int
    last_success: datetime | None
    last_error: str | None


class EdgeOut(BaseModel):
    role: str  # "edge" (forwards to a site), "site" (accepts nodes), "edge+site" or "standalone"
    uplink: UplinkOut | None
    site_mtls: bool
    nodes: list[NodeOut]


def _at(ts: float | None) -> datetime | None:
    return None if ts is None else datetime.fromtimestamp(ts, UTC)


def ingest_route(body: IngestIn, request: Request) -> IngestOut:
    site: EdgeSite | None = getattr(request.app.state, "edge", None)
    via_mtls = bool(getattr(request.app.state, "edge_via_mtls", False))
    if site is None or not site.enabled:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This server does not accept edge nodes")
    if site.mtls and not via_mtls:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Edge ingest needs mutual TLS: use the mTLS port")
    auth = request.headers.get("authorization", "")
    token = auth.removeprefix("Bearer ").strip() if auth.startswith("Bearer ") else ""
    try:
        through = site.ingest(body.node, token, [i.model_dump() for i in body.events], via_mtls)
    except EdgeAuthError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Unknown node or wrong token") from None
    return IngestOut(accepted_through=through)


router.add_api_route("/edge/ingest", ingest_route, methods=["POST"], response_model=IngestOut)


@router.get("/edge", response_model=EdgeOut)
def edge_status(request: Request) -> EdgeOut:
    site: EdgeSite | None = getattr(request.app.state, "edge", None)
    uplink: Uplink | None = getattr(request.app.state, "uplink", None)
    accepting = site is not None and site.enabled
    role = {(True, True): "edge+site", (True, False): "edge", (False, True): "site"}.get(
        (uplink is not None, accepting), "standalone"
    )
    up = None
    if uplink is not None:
        s = uplink.status()
        up = UplinkOut(
            site_url=s.site_url, node_id=s.node_id, connected=s.connected, mtls=s.mtls, backlog=s.backlog,
            sent=s.sent, dropped=s.dropped, last_success=_at(s.last_success), last_error=s.last_error,
        )  # fmt: skip
    nodes = [
        NodeOut(
            node=n.node,
            last_seq=n.last_seq,
            events=n.events,
            rejected=n.rejected,
            last_seen=_at(n.last_seen),
            via_mtls=n.via_mtls,
        )
        for n in (site.nodes() if site is not None else [])
    ]
    return EdgeOut(role=role, uplink=up, site_mtls=bool(site and site.mtls), nodes=nodes)
