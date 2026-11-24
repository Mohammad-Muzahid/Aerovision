# NVIDIA CUDA

> Not available on the development Mac. This describes the deployment target; nothing here is simulated.

- PyTorch with CUDA is the reference path on NVIDIA GPUs and the source for ONNX/TensorRT export.
- `AEROVISION_INFERENCE_BACKEND=auto` selects CUDA first when present (see `inference/base/device.py`).
- Targets: data-centre GPUs (e.g. L4, A10) and Jetson Orin at the edge.
- Deployment images build from NVIDIA's CUDA base images; the CUDA toolkit, driver and cuDNN versions are pinned
  per image and recorded with every benchmark.
- Monitoring: NVIDIA DCGM exporter for GPU utilisation, memory, temperature and power (real values only; the
  dashboard shows GPU utilisation only when it is measured).
