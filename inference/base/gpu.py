"""Live GPU utilisation, read from the operating system (never estimated).

- macOS (Apple silicon and Intel): ``ioreg`` exposes the GPU driver's ``PerformanceStatistics``, including
  ``Device Utilization %``. No admin rights are needed.
- NVIDIA: ``nvidia-smi``.

The figure covers the whole GPU, so it includes the display and other apps, not only YOLO. When neither source
is available the reading is ``None`` and the dashboard shows that, rather than a made-up number.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import dataclass

_TIMEOUT_SECONDS = 2.0
_UTIL = re.compile(r'"Device Utilization %"\s*=\s*(\d+)')
_MEM = re.compile(r'"In use system memory"\s*=\s*(\d+)')


@dataclass(frozen=True)
class GpuReading:
    utilisation_pct: float
    memory_in_use_bytes: int | None
    source: str  # "macos-ioreg" or "nvidia-smi"


def parse_ioreg(text: str) -> GpuReading | None:
    """Reads the first GPU's utilisation from ``ioreg -r -d 1 -c IOAccelerator`` output."""
    util = _UTIL.search(text)
    if not util:
        return None
    mem = _MEM.search(text)
    return GpuReading(float(util.group(1)), int(mem.group(1)) if mem else None, "macos-ioreg")


def parse_nvidia_smi(text: str) -> GpuReading | None:
    """Reads ``utilization.gpu,memory.used`` CSV (no header, no units; memory in MiB), averaged over GPUs."""
    rows = [r.split(",") for r in text.strip().splitlines() if r.strip()]
    try:
        utils = [float(r[0]) for r in rows]
        mem = sum(int(float(r[1])) for r in rows) * 1024 * 1024
    except (IndexError, ValueError):
        return None
    if not utils:
        return None
    return GpuReading(sum(utils) / len(utils), mem, "nvidia-smi")


def _run(cmd: list[str]) -> str | None:
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=_TIMEOUT_SECONDS, check=False)  # noqa: S603
    except (OSError, subprocess.TimeoutExpired):
        return None
    return out.stdout if out.returncode == 0 else None


def read_gpu() -> GpuReading | None:
    if shutil.which("nvidia-smi"):
        text = _run(
            ["nvidia-smi", "--query-gpu=utilization.gpu,memory.used", "--format=csv,noheader,nounits"]
        )
        if text and (reading := parse_nvidia_smi(text)):
            return reading
    if shutil.which("ioreg"):
        text = _run(["ioreg", "-r", "-d", "1", "-c", "IOAccelerator"])
        if text:
            return parse_ioreg(text)
    return None
