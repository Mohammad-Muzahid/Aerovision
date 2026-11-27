"""Liveness (/health), readiness (/ready) and Prometheus metrics (/metrics)."""

from fastapi import APIRouter, Depends, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from backend import __version__
from backend.config.settings import Settings, get_settings
from backend.schemas.health import HealthResponse, ReadinessResponse
from backend.services.status import component_statuses, is_ready

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health(settings: Settings = Depends(get_settings)) -> HealthResponse:  # noqa: B008
    """The process is up and answering. Cheap: suitable for a liveness probe."""
    return HealthResponse(status="ok", service=settings.app_name, version=__version__)


@router.get("/ready", response_model=ReadinessResponse)
def ready(
    response: Response,
    request: Request,
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> ReadinessResponse:
    """Whether the service can take traffic. 503 when a configured dependency is down."""
    components = component_statuses(settings, request.app.state.cameras.health(), request.app.state)
    ok = is_ready(components)
    if not ok:
        response.status_code = 503
    return ReadinessResponse(ready=ok, components=components)


@router.get("/metrics", include_in_schema=False)
def metrics(request: Request) -> Response:
    from backend.core.metrics import platform_metrics  # noqa: PLC0415

    return Response(generate_latest() + platform_metrics(request.app.state), media_type=CONTENT_TYPE_LATEST)
