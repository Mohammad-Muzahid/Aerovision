"""System information for the dashboard: component status and the compute hardware actually present."""

from fastapi import APIRouter, Depends, Request

from backend.config.settings import Settings, get_settings
from backend.schemas.health import ComponentStatus, HardwareResponse
from backend.services.status import component_statuses
from inference.base.device import detect_devices

router = APIRouter(prefix="/system", tags=["system"])


@router.get("/status", response_model=list[ComponentStatus])
def status(request: Request, settings: Settings = Depends(get_settings)) -> list[ComponentStatus]:  # noqa: B008
    return component_statuses(settings, request.app.state.cameras.health())


@router.get("/hardware", response_model=HardwareResponse)
def hardware(settings: Settings = Depends(get_settings)) -> HardwareResponse:  # noqa: B008
    report = detect_devices()
    return HardwareResponse(
        machine=report.machine,
        system=report.system,
        torch_installed=report.torch_installed,
        torch_version=report.torch_version,
        mps_available=report.mps_available,
        cuda_available=report.cuda_available,
        cuda_devices=report.cuda_devices,
        selected_backend=settings.inference_backend.value,
        best_device=report.best_device,
    )
