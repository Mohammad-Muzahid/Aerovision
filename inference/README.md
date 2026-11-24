# inference — hardware abstraction

Every model runs through `InferenceBackend` (`base/backend.py`). The pipeline asks for a backend by name
(`AEROVISION_INFERENCE_BACKEND`) and never imports a GPU library itself.

| Folder | Backend | Where it runs |
|---|---|---|
| `base/` | The interface and real device detection (`device.py`) | Everywhere |
| `mps/` | PyTorch on Apple Metal (MPS) | Apple Silicon Macs |
| `onnx/` | ONNX Runtime (CPU, CoreML, CUDA execution providers) | Everywhere |
| `tensorrt/` | TensorRT engines, FP16 and INT8 | NVIDIA GPUs and Jetson only |
| `benchmark/` | One benchmark harness for all backends; results go to `/benchmarks/results` | Everywhere |

Code in `tensorrt/` is imported only when that backend is selected, so a Mac never needs NVIDIA packages.
