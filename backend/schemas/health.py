"""Response models for health, readiness and component status."""

from enum import StrEnum

from pydantic import BaseModel


class ComponentState(StrEnum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    DOWN = "down"
    NOT_CONFIGURED = "not_configured"  # planned for a later phase; never reported as healthy


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str


class ComponentStatus(BaseModel):
    name: str
    state: ComponentState
    detail: str
    phase: str | None = None  # the development phase that brings this component online


class ReadinessResponse(BaseModel):
    ready: bool
    components: list[ComponentStatus]


class HardwareResponse(BaseModel):
    machine: str
    system: str
    torch_installed: bool
    torch_version: str | None
    mps_available: bool
    cuda_available: bool
    cuda_devices: list[str]
    selected_backend: str
    best_device: str


class GpuResponse(BaseModel):
    available: bool
    utilisation_pct: float | None = None
    memory_in_use_bytes: int | None = None
    source: str | None = None
