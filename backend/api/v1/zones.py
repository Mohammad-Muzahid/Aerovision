"""Zones drawn on camera images, live alerts, and zone occupancy over the last hour."""

from dataclasses import asdict

from fastapi import APIRouter, HTTPException, Request, Response, status

from backend.schemas.zones import AlertOut, AlertsOut, OccupancyOut, ZoneIn, ZoneOut, ZoneStatsOut
from backend.services.cameras import (
    CameraManager,
    CameraNotFoundError,
    ZoneError,
    ZoneNotFoundError,
)
from backend.services.monitor import Monitor
from cv.analytics.zones import Zone, ZoneStats

router = APIRouter(tags=["zones"])


def _cameras(request: Request) -> CameraManager:
    manager: CameraManager = request.app.state.cameras
    return manager


def _monitor(request: Request) -> Monitor:
    monitor: Monitor = request.app.state.monitor
    return monitor


def _out(zone: Zone, stats: ZoneStats | None) -> ZoneOut:
    return ZoneOut(
        id=zone.id,
        camera_id=zone.camera_id,
        name=zone.name,
        kind=zone.kind,
        points=list(zone.points),
        capacity=zone.capacity,
        stats=ZoneStatsOut.model_validate(asdict(stats)) if stats else None,
    )


def _save(request: Request, body: ZoneIn, zone_id: str | None = None) -> ZoneOut:
    manager = _cameras(request)
    try:
        zone = manager.save_zone(
            body.camera_id, body.name, body.kind, body.points, body.capacity, zone_id=zone_id
        )
    except CameraNotFoundError:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"No camera {body.camera_id}") from None
    except ZoneNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"No zone {zone_id}") from None
    except ZoneError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from None
    return next(_out(z, s) for z, s in manager.zones() if z.id == zone.id)


@router.get("/zones", response_model=list[ZoneOut])
def list_zones(request: Request) -> list[ZoneOut]:
    return [_out(z, s) for z, s in _cameras(request).zones()]


@router.post("/zones", response_model=ZoneOut, status_code=status.HTTP_201_CREATED)
def add_zone(body: ZoneIn, request: Request) -> ZoneOut:
    return _save(request, body)


@router.put("/zones/{zone_id}", response_model=ZoneOut)
def update_zone(zone_id: str, body: ZoneIn, request: Request) -> ZoneOut:
    return _save(request, body, zone_id)


@router.delete("/zones/{zone_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_zone(zone_id: str, request: Request) -> Response:
    try:
        _cameras(request).delete_zone(zone_id)
    except ZoneNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"No zone {zone_id}") from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/alerts", response_model=AlertsOut)
def alerts(request: Request) -> AlertsOut:
    active, recent = _monitor(request).alerts()
    return AlertsOut(
        active=[AlertOut.model_validate(asdict(a)) for a in active],
        recent=[AlertOut.model_validate(asdict(a)) for a in recent],
    )


@router.get("/analytics/occupancy", response_model=OccupancyOut)
def occupancy(request: Request) -> OccupancyOut:
    monitor = _monitor(request)
    return OccupancyOut(
        sample_seconds=monitor.sample_seconds,
        zones=[_out(z, s) for z, s in _cameras(request).zones()],
        samples=[{"at": s.at, **s.zones} for s in monitor.occupancy()],
    )
