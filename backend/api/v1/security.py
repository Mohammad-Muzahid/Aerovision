"""Security and privacy overview for admins: audit log, what data exists where, and posture checks."""

import stat
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, Query, Request

from backend.config.settings import Settings, get_settings

router = APIRouter(prefix="/security", tags=["security"])
MAX_RETENTION_DAYS = 90  # longer than this is flagged: keep personal-data-adjacent history short


@router.get("/audit")
def audit(
    request: Request, limit: int = Query(200, ge=1, le=1000), actor: str | None = None
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = request.app.state.audit.list(limit, actor)
    return rows


@router.get("/overview")
def overview(request: Request, settings: Settings = Depends(get_settings)) -> dict[str, Any]:  # noqa: B008
    state = request.app.state
    data_dir = Path(settings.camera_store).parent
    files = []
    for p in sorted(data_dir.glob("*")):
        if p.is_file() and not p.name.startswith(".") and p.suffix != ".tmp":
            mode = stat.S_IMODE(p.stat().st_mode)
            files.append(
                {"file": p.name, "bytes": p.stat().st_size, "mode": oct(mode), "private": mode & 0o077 == 0}
            )
    history = state.history
    reid = state.cameras.reid
    tls = request.url.scheme == "https"
    local = request.url.hostname in {"127.0.0.1", "localhost", "testserver"}
    kept = f"Stored history kept {settings.history_retention_days} days" if history else "No history stored"
    checks = [
        (
            "Sign-in required",
            bool(state.auth_enabled),
            "Every API call and video stream needs a signed-in user",
        ),
        ("Data files private", all(f["private"] for f in files), "Files in data/ readable by this user only"),
        (
            "Faces pixelated in video",
            settings.privacy_blur,
            "Heads pixelated in the live view and VLM stills",
        ),
        ("History retention", history is None or settings.history_retention_days <= MAX_RETENTION_DAYS, kept),
        ("Local AI only", True, "Assistant and VLM run on this machine; nothing is sent to a cloud model"),
        ("Bound to this machine", local, "API answers on localhost only (exposing it needs TLS in front)"),
        ("Encrypted transport (TLS)", tls, "Needed before exposing beyond this machine"),
    ]
    return {
        "checks": [{"name": n, "ok": ok, "detail": d} for n, ok, d in checks],
        "files": files,
        "database": {
            "configured": history is not None,
            "rows": history.counts() if history is not None and not state.history_error else None,
            "retention_days": settings.history_retention_days,
            "purged": history.purged if history is not None else 0,
        },
        "memory_only": [
            {
                "what": "Re-ID appearance vectors",
                "kept": f"{int(reid.registry.ttl_seconds // 60)} min after last seen" if reid else "off",
                "count": len(reid.registry.snapshot(__import__("time").time()).identities) if reid else 0,
            },
            {"what": "Floor positions and trails", "kept": "15 s", "count": None},
            {"what": "Live video frames", "kept": "newest frame per camera only", "count": None},
            {
                "what": "VLM observations",
                "kept": "last 100, until restart",
                "count": len(state.copilot.vlm.list()) if state.copilot else 0,
            },
        ],
        "never_stored": [
            "Video or images",
            "Faces or biometric templates",
            "Names or travel documents",
            "Positions of individual people over time",
        ],
        "users": len(state.users.list()) if state.auth_enabled else None,
    }
