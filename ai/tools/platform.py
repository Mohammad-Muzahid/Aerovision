"""Typed, read-only tools over live platform data. The assistant can only state what these return.

Each tool returns plain JSON-able data with an ``as_of`` time. None of them changes anything: the assistant
cannot switch cameras, edit zones or clear alerts.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

Json = dict[str, Any]


@dataclass
class PlatformContext:
    cameras: Any  # backend.services.cameras.CameraManager
    monitor: Any  # backend.services.monitor.Monitor
    history: Any | None  # backend.repositories.history.HistoryStore
    rag: Any | None  # ai.rag.index.RagIndex
    timezone: str = "Asia/Dubai"
    current_model: Callable[[], Json] | None = None


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def get_cameras(ctx: PlatformContext) -> Json:
    rows = []
    for record, pipeline in ctx.cameras.list():
        s = pipeline.stats() if pipeline else None
        rows.append(
            {
                "camera": record.name,
                "camera_id": record.id,
                "switched_on": record.enabled,
                "state": str(s.state) if s else "stopped",
                "processed_fps": round(s.processed_fps, 1) if s and s.processed_fps else None,
                "objects_in_view": s.counts if s else {},
                "capture_to_screen_ms": round(s.stage_ms["end_to_end"])
                if s and s.stage_ms.get("end_to_end")
                else None,
                "last_error": s.last_error if s else None,
            }
        )
    return {"as_of": _now(), "cameras": rows}


def get_zones(ctx: PlatformContext) -> Json:
    names = {r.id: r.name for r, _ in ctx.cameras.list()}
    rows = []
    for zone, s in ctx.cameras.zones():
        rows.append(
            {
                "zone": zone.name,
                "type": str(zone.kind),
                "camera": names.get(zone.camera_id, zone.camera_id),
                "capacity": zone.capacity,
                "people_now": s.occupancy if s else None,
                "level": str(s.level) if s else "camera not live",
                "average_stay_seconds": round(s.mean_dwell_seconds) if s and s.mean_dwell_seconds else None,
                "entries": s.entries if s else None,
                "exits": s.exits if s else None,
            }
        )
    return {"as_of": _now(), "zones": rows, "note": "people_now counts feet inside the drawn zone"}


def get_alerts(ctx: PlatformContext) -> Json:
    active, recent = ctx.monitor.alerts()

    def row(a: Any) -> Json:
        return {
            "title": a.title,
            "detail": a.detail,
            "severity": str(a.severity),
            "raised_at": a.raised_at,
            "cleared_at": a.cleared_at,
        }

    return {
        "as_of": _now(),
        "active": [row(a) for a in active],
        "recently_cleared": [row(a) for a in recent[:10]],
    }


def get_reid_summary(ctx: PlatformContext) -> Json:
    if ctx.cameras.reid is None:
        return {"as_of": _now(), "available": False, "reason": "Re-ID is switched off"}
    names = {r.id: r.name for r, _ in ctx.cameras.list()}
    snap = ctx.cameras.reid.registry.snapshot(time.time())
    return {
        "as_of": _now(),
        "people_in_view_now_unique": snap.active_people,
        "identities_last_30_min": len(snap.identities),
        "seen_on_two_or_more_cameras": snap.cross_camera,
        "handovers": [
            {
                "from": names.get(h.from_camera, h.from_camera),
                "to": names.get(h.to_camera, h.to_camera),
                "count": h.count,
                "mean_transit_seconds": h.mean_transit_seconds,
            }
            for h in snap.handovers
        ],
    }


def get_floor(ctx: PlatformContext) -> Json:
    snap = ctx.cameras.floor.snapshot(time.monotonic())
    names = {r.id: r.name for r, _ in ctx.cameras.list()}
    return {
        "as_of": _now(),
        "calibrated_cameras": [
            {"camera": names.get(c.camera_id, c.camera_id), "error_m": c.error_m} for c in snap.cameras
        ],
        "people_on_floor": len(snap.people),
        "positions_m": [
            {"id": p.id if ":" not in p.id else "untracked", "x": p.x, "y": p.y} for p in snap.people
        ][:30],
    }


def get_history(ctx: PlatformContext, days: int = 7) -> Json:
    if ctx.history is None:
        return {"available": False, "reason": "No database connected; history is not stored"}
    days = max(1, min(int(days), 90))
    since = datetime.now(UTC) - timedelta(days=days)
    by_hour = ctx.history.hour_of_day(since, ctx.timezone)
    busiest: dict[str, list[Json]] = {}
    for r in by_hour:
        busiest.setdefault(r["zone_name"], []).append(
            {"hour": int(r["hour"]), "mean_people": round(float(r["mean"]), 1)}
        )
    for z, rows in busiest.items():
        busiest[z] = sorted(rows, key=lambda x: -x["mean_people"])[:3]
    return {
        "as_of": _now(),
        "days": days,
        "timezone": ctx.timezone,
        "busiest_hours_by_zone": busiest,
        "alerts_per_day": [
            {"day": str(r["day"]), "type": r["type"], "count": r["count"]}
            for r in ctx.history.alerts_per_day(since, ctx.timezone)
        ],
    }


def get_model_performance(ctx: PlatformContext) -> Json:
    out: Json = {"as_of": _now(), "in_use": ctx.current_model() if ctx.current_model else None, "live": []}
    for record, pipeline in ctx.cameras.list():
        s = pipeline.stats() if pipeline else None
        if s and str(s.state) == "live":
            out["live"].append(
                {
                    "camera": record.name,
                    "device": s.device,
                    "processed_fps": s.processed_fps,
                    "model_ms": s.stage_ms.get("inference"),
                    "detect_and_track_ms": s.stage_ms.get("detect_track_total"),
                }
            )
    return out


def search_runbooks(ctx: PlatformContext, query: str) -> Json:
    if ctx.rag is None or ctx.rag.size == 0:
        return {"available": False, "reason": "Runbook search is not ready"}
    hits = ctx.rag.search(query, k=3)
    return {
        "hits": [{"source": h.source, "section": h.heading, "text": h.text, "score": h.score} for h in hits]
    }


def _fn(
    name: str, description: str, properties: Json | None = None, required: list[str] | None = None
) -> Json:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {"type": "object", "properties": properties or {}, "required": required or []},
        },
    }


TOOLS: dict[str, tuple[Callable[..., Json], Json]] = {
    "get_cameras": (
        get_cameras,
        _fn("get_cameras", "Every camera: state (live/offline), FPS, objects in view, last error."),
    ),
    "get_zones": (
        get_zones,
        _fn("get_zones", "Every zone: people now, capacity, level, average stay, entries and exits."),
    ),
    "get_alerts": (
        get_alerts,
        _fn("get_alerts", "Active alerts and recently cleared ones (camera offline, zone over capacity)."),
    ),
    "get_reid_summary": (
        get_reid_summary,
        _fn(
            "get_reid_summary",
            "Cross-camera Re-ID: unique people now, people seen on 2+ cameras, camera-to-camera handovers.",
        ),
    ),
    "get_floor": (
        get_floor,
        _fn("get_floor", "People positions on the terminal floor (metres) from calibrated cameras."),
    ),
    "get_history": (
        get_history,
        _fn(
            "get_history",
            "Stored history: busiest hours per zone and alerts per day.",
            {"days": {"type": "integer", "description": "How many days back, 1 to 90"}},
        ),
    ),
    "get_model_performance": (
        get_model_performance,
        _fn("get_model_performance", "Models in use and their live speed per camera."),
    ),
    "search_runbooks": (
        search_runbooks,
        _fn(
            "search_runbooks",
            "Search the operations runbooks and documentation for guidance on what to do.",
            {"query": {"type": "string", "description": "What to look up"}},
            ["query"],
        ),
    ),
}
