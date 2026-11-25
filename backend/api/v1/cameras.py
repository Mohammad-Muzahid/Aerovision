"""Cameras: add, list, switch on and off, remove, and watch the annotated live stream."""

import asyncio
from collections.abc import AsyncIterator
from dataclasses import asdict

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from backend.schemas.cameras import CameraCreate, CameraOut, CameraStatsOut
from backend.services.cameras import (
    CameraLimitError,
    CameraManager,
    CameraNotFoundError,
    CameraRecord,
)
from video.pipelines.camera import CameraPipeline
from video.sources.base import SourceError, SourceSpec

router = APIRouter(prefix="/cameras", tags=["cameras"])
BOUNDARY = "frame"


def get_cameras(request: Request) -> CameraManager:
    manager: CameraManager = request.app.state.cameras
    return manager


Cameras = Depends(get_cameras)


def _out(record: CameraRecord, pipeline: CameraPipeline | None) -> CameraOut:
    stats = CameraStatsOut.model_validate(asdict(pipeline.stats())) if pipeline else None
    return CameraOut(
        id=record.id,
        name=record.name,
        kind=record.kind,
        target=record.spec.display_target,
        enabled=record.enabled,
        mirror=record.mirror,
        created_at=record.created_at,
        stats=stats,
    )


def _find(manager: CameraManager, camera_id: str) -> tuple[CameraRecord, CameraPipeline | None]:
    try:
        return manager.get(camera_id)
    except CameraNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"No camera {camera_id}") from None


@router.get("", response_model=list[CameraOut])
def list_cameras(manager: CameraManager = Cameras) -> list[CameraOut]:
    return [_out(r, p) for r, p in manager.list()]


@router.post("", response_model=CameraOut, status_code=status.HTTP_201_CREATED)
def add_camera(body: CameraCreate, manager: CameraManager = Cameras) -> CameraOut:
    try:
        record = manager.add(body.name, SourceSpec(body.kind, body.target))
    except SourceError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from None
    except CameraLimitError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from None
    return _out(*manager.get(record.id))


@router.get("/{camera_id}", response_model=CameraOut)
def get_camera(camera_id: str, manager: CameraManager = Cameras) -> CameraOut:
    return _out(*_find(manager, camera_id))


@router.delete("/{camera_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_camera(camera_id: str, manager: CameraManager = Cameras) -> Response:
    _find(manager, camera_id)
    manager.remove(camera_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{camera_id}/start", response_model=CameraOut)
def start_camera(camera_id: str, manager: CameraManager = Cameras) -> CameraOut:
    _find(manager, camera_id)
    manager.set_enabled(camera_id, enabled=True)
    return _out(*manager.get(camera_id))


@router.post("/{camera_id}/stop", response_model=CameraOut)
def stop_camera(camera_id: str, manager: CameraManager = Cameras) -> CameraOut:
    _find(manager, camera_id)
    manager.set_enabled(camera_id, enabled=False)
    return _out(*manager.get(camera_id))


class CameraPatch(BaseModel):
    mirror: bool


@router.patch("/{camera_id}", response_model=CameraOut)
def update_camera(camera_id: str, body: CameraPatch, manager: CameraManager = Cameras) -> CameraOut:
    _find(manager, camera_id)
    manager.set_mirror(camera_id, mirror=body.mirror)
    return _out(*manager.get(camera_id))


@router.get("/{camera_id}/snapshot", responses={200: {"content": {"image/jpeg": {}}}})
def snapshot(camera_id: str, manager: CameraManager = Cameras) -> Response:
    _, pipeline = _find(manager, camera_id)
    jpeg = pipeline.latest_jpeg()[1] if pipeline else None
    if jpeg is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "No frame yet")
    return Response(jpeg, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@router.get(
    "/{camera_id}/stream",
    responses={200: {"content": {f"multipart/x-mixed-replace; boundary={BOUNDARY}": {}}}},
)
async def stream(camera_id: str, request: Request, manager: CameraManager = Cameras) -> StreamingResponse:
    """The annotated live view as MJPEG, which an ``<img>`` tag plays directly. Frames are never stored."""
    _find(manager, camera_id)

    async def frames() -> AsyncIterator[bytes]:
        last = -1
        while not await request.is_disconnected():
            try:
                _, pipeline = manager.get(camera_id)
            except CameraNotFoundError:
                return
            seq, jpeg = pipeline.latest_jpeg() if pipeline else (last, None)
            if jpeg is not None and seq != last:
                last = seq
                yield (
                    f"--{BOUNDARY}\r\nContent-Type: image/jpeg\r\n"
                    f"Content-Length: {len(jpeg)}\r\n\r\n".encode()
                    + jpeg
                    + b"\r\n"
                )
            await asyncio.sleep(0.015)

    return StreamingResponse(
        frames(),
        media_type=f"multipart/x-mixed-replace; boundary={BOUNDARY}",
        headers={"Cache-Control": "no-store"},
    )
