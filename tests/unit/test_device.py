from inference.base.device import DeviceReport, detect_devices


def test_best_device_prefers_cuda_then_mps_then_cpu():
    base = {"machine": "x", "system": "y", "torch_installed": True}
    assert DeviceReport(cuda_available=True, mps_available=True, **base).best_device == "cuda"
    assert DeviceReport(mps_available=True, **base).best_device == "mps"
    assert DeviceReport(**base).best_device == "cpu"


def test_detect_devices_runs_on_this_machine():
    report = detect_devices()
    assert report.machine
    if not report.torch_installed:
        assert report.best_device == "cpu"
