"""Finds which compute devices this machine really has. Nothing here is simulated: if PyTorch is not
installed, or a device is not present, the report says so."""

import importlib.util
import platform
from dataclasses import dataclass, field


@dataclass(frozen=True)
class DeviceReport:
    machine: str
    system: str
    torch_installed: bool
    torch_version: str | None = None
    mps_available: bool = False
    cuda_available: bool = False
    cuda_devices: list[str] = field(default_factory=list)

    @property
    def best_device(self) -> str:
        """The device the ``auto`` backend would choose: CUDA, then Apple MPS, then CPU."""
        if self.cuda_available:
            return "cuda"
        if self.mps_available:
            return "mps"
        return "cpu"


def detect_devices() -> DeviceReport:
    machine, system = platform.machine(), platform.system()
    if importlib.util.find_spec("torch") is None:
        return DeviceReport(machine=machine, system=system, torch_installed=False)
    import torch  # noqa: PLC0415  lazy: the API must start without the CV extras installed

    cuda = bool(torch.cuda.is_available())
    names = [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())] if cuda else []
    return DeviceReport(
        torch_installed=True,
        torch_version=str(torch.__version__),
        mps_available=bool(torch.backends.mps.is_available()),
        cuda_available=cuda,
        cuda_devices=names,
        machine=machine,
        system=system,
    )
