from inference.base import gpu

IOREG = (
    "+-o AGXAcceleratorG14X  <class AGXAcceleratorG14X>\n"
    '    "PerformanceStatistics" = {"In use system memory (driver)"=0,"Alloc system memory"=5327503360,'
    '"Tiler Utilization %"=15,"Renderer Utilization %"=58,"Device Utilization %"=60,'
    '"In use system memory"=1593442304}\n'
)


def test_parse_ioreg_reads_device_utilisation_and_memory():
    r = gpu.parse_ioreg(IOREG)
    assert r is not None
    assert r.utilisation_pct == 60.0
    assert r.memory_in_use_bytes == 1593442304
    assert r.source == "macos-ioreg"


def test_parse_ioreg_without_statistics_is_none():
    assert gpu.parse_ioreg("+-o IOAccelerator") is None


def test_parse_nvidia_smi_averages_gpus_and_sums_memory():
    r = gpu.parse_nvidia_smi("40, 1000\n60, 3000\n")
    assert r is not None
    assert r.utilisation_pct == 50.0
    assert r.memory_in_use_bytes == 4000 * 1024 * 1024


def test_parse_nvidia_smi_garbage_is_none():
    assert gpu.parse_nvidia_smi("N/A\n") is None
    assert gpu.parse_nvidia_smi("") is None


def test_read_gpu_returns_none_when_no_tool(monkeypatch):
    monkeypatch.setattr(gpu.shutil, "which", lambda _: None)
    assert gpu.read_gpu() is None


def test_gpu_endpoint_reports_unavailable(monkeypatch, client):
    monkeypatch.setattr("backend.api.v1.system.read_gpu", lambda: None)
    assert client.get("/api/v1/system/gpu").json() == {
        "available": False,
        "utilisation_pct": None,
        "memory_in_use_bytes": None,
        "source": None,
    }
