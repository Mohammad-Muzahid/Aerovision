"""Camera calibration (image → floor) and live floor positions for the 3D Spatial View."""

import time

from fastapi import APIRouter, HTTPException, Request, Response, status

from backend.schemas.spatial import (
    CalibrationIn,
    CalibrationOut,
    DensityCellOut,
    FloorCameraOut,
    FloorPersonOut,
    SpatialOut,
)
from backend.services.cameras import CameraManager, CameraNotFoundError
from cv.calibration.homography import Calibration, CalibrationError, coverage

router = APIRouter(tags=["spatial"])


def _cameras(request: Request) -> CameraManager:
    manager: CameraManager = request.app.state.cameras
    return manager


def _out(cal: Calibration) -> CalibrationOut:
    return CalibrationOut(
        camera_id=cal.camera_id,
        image_points=cal.image_points,
        floor_points=cal.floor_points,
        error_m=cal.error_m,
        coverage=coverage(cal),
    )


@router.get("/calibration", response_model=list[CalibrationOut])
def list_calibrations(request: Request) -> list[CalibrationOut]:
    return [_out(c) for c in _cameras(request).floor.calibrations()]


@router.put("/calibration/{camera_id}", response_model=CalibrationOut)
def save_calibration(camera_id: str, body: CalibrationIn, request: Request) -> CalibrationOut:
    try:
        cal = _cameras(request).save_calibration(camera_id, body.image_points, body.floor_points)
    except CameraNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Camera not found") from None
    except CalibrationError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from None
    return _out(cal)


@router.delete("/calibration/{camera_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_calibration(camera_id: str, request: Request) -> Response:
    try:
        _cameras(request).delete_calibration(camera_id)
    except CameraNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No calibration for this camera") from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/spatial", response_model=SpatialOut)
def spatial(request: Request) -> SpatialOut:
    snap = _cameras(request).floor.snapshot(time.monotonic())
    return SpatialOut(
        width=snap.width,
        height=snap.height,
        cell=snap.cell,
        window_seconds=snap.window_seconds,
        people=[FloorPersonOut(id=p.id, x=p.x, y=p.y, cameras=p.cameras, trail=p.trail) for p in snap.people],
        cameras=[
            FloorCameraOut(camera_id=c.camera_id, error_m=c.error_m, coverage=c.coverage)
            for c in snap.cameras
        ],
        density=[DensityCellOut(col=c, row=r, person_seconds=v) for c, r, v in snap.density],
    )
