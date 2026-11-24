"""System information for the dashboard: component status and the compute hardware actually present."""

from fastapi import APIRouter, Depends, Request

from backend.config.settings import Settings, get_settings
from backend.schemas.health import ComponentStatus, GpuResponse, HardwareResponse
from backend.services.status import component_statuses
from inference.base.device import detect_devices
from inference.base.gpu import read_gpu

router = APIRouter(prefix="/system", tags=["system"])


@router.get("/status", response_model=list[ComponentStatus])
def status(request: Request, settings: Settings = Depends(get_settings)) -> list[ComponentStatus]:  # noqa: B008
    return component_statuses(settings, request.app.state.cameras.health(), request.app.state)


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


@router.get("/gpu", response_model=GpuResponse)
def gpu() -> GpuResponse:
    """Whole-GPU utilisation right now, read from the OS. ``available`` is false when it cannot be read."""
    reading = read_gpu()
    if reading is None:
        return GpuResponse(available=False)
    return GpuResponse(
        available=True,
        utilisation_pct=reading.utilisation_pct,
        memory_in_use_bytes=reading.memory_in_use_bytes,
        source=reading.source,
    )
