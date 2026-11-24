import pytest

from inference.base.backend import ModelSpec
from inference.base.device import BackendUnavailableError
from inference.tensorrt.backend import TensorRTBackend


def test_tensorrt_reports_why_it_cannot_run_here():
    torch = pytest.importorskip("torch")
    if torch.cuda.is_available():
        pytest.skip("this machine has CUDA")
    with pytest.raises(BackendUnavailableError, match="NVIDIA"):
        TensorRTBackend().load(ModelSpec("yolo26s", "models/detection/yolo26s.engine", (960, 960), "fp16"))


def test_infer_before_load_is_an_error():
    with pytest.raises(RuntimeError):
        TensorRTBackend().infer(None)
