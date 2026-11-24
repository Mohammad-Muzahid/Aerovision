"""Operator settings: read everything that shapes the pipeline, change the safe subset."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import ValidationError

from backend.config.settings import Settings, get_settings
from backend.services.runtime_settings import DETECTION_FIELDS, RuntimeSettings, available_models

router = APIRouter(prefix="/settings", tags=["settings"])


def _runtime(request: Request) -> RuntimeSettings:
    runtime: RuntimeSettings = request.app.state.runtime_settings
    return runtime


@router.get("")
def read(request: Request, settings: Settings = Depends(get_settings)) -> dict[str, Any]:  # noqa: B008
    return {
        "values": _runtime(request).current().model_dump(),
        "options": {"model_weights": available_models(), "detection_image_size": [640, 800, 960, 1280]},
        "fixed": {  # set in .env; shown so operators know, never editable from a browser
            "inference_backend": settings.inference_backend.value,
            "max_cameras": settings.max_cameras,
            "reid_enabled": settings.reid_enabled,
            "ai_enabled": settings.ai_enabled,
            "database": "configured" if settings.database_url else "not configured",
            "redis": "configured" if settings.redis_url else "not configured",
            "kafka": "configured" if settings.kafka_bootstrap_servers else "not configured",
            "environment": settings.environment.value,
        },
    }


@router.put("")
def update(changes: dict[str, Any], request: Request) -> dict[str, Any]:
    runtime = _runtime(request)
    try:
        cfg, changed = runtime.update(changes)
    except ValidationError as exc:
        first = exc.errors()[0]
        field = ".".join(str(p) for p in first["loc"])
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"{field}: {first['msg']}") from None
    session = getattr(request.state, "session", None)
    if changed:
        request.app.state.audit.record(
            session.username if session else "local", "settings.update", ", ".join(changed),
            {k: getattr(cfg, k) for k in changed},
        )  # fmt: skip
    return {
        "values": cfg.model_dump(),
        "changed": changed,
        "cameras_restarted": bool(DETECTION_FIELDS & set(changed)),
    }
