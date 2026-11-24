import pytest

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


def test_backend_names_resolve_to_real_devices_or_fail_clearly():
    from inference.base.device import BackendUnavailableError, DeviceReport, resolve_torch_device

    mac = DeviceReport(machine="arm64", system="Darwin", torch_installed=True, mps_available=True)
    plain = DeviceReport(machine="x86_64", system="Linux", torch_installed=True)
    assert resolve_torch_device("auto", mac) == "mps"
    assert resolve_torch_device("auto", plain) == "cpu"
    assert resolve_torch_device("cpu", mac) == "cpu"
    for backend, report in (("mps", plain), ("tensorrt", mac), ("onnx", mac), ("cuda?", mac)):
        with pytest.raises(BackendUnavailableError):
            resolve_torch_device(backend, report)
    no_torch = DeviceReport(machine="arm64", system="Darwin", torch_installed=False)
    with pytest.raises(BackendUnavailableError, match="make setup"):
        resolve_torch_device("auto", no_torch)
