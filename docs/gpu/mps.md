# Apple Silicon: PyTorch MPS

**Verified on this machine (Phase 0):** Apple M5 Pro, 16-core GPU, Metal 4, 24 GB unified memory, macOS 26.7.1,
PyTorch 2.15.0, `torch.backends.mps.is_available() == True`, a 1024×1024 matrix multiply ran on `mps`.
The API reports the same at `GET /api/v1/system/hardware`.

## What MPS gives us

- GPU inference and training for PyTorch models on the Mac, with unified memory (no host↔device copies over PCIe).
- Good for development, demos and moderate stream counts.

## Limits to keep in mind

- Some PyTorch operators fall back to CPU (`PYTORCH_ENABLE_MPS_FALLBACK=1` makes this explicit); fallbacks are
  slow and are logged when found.
- No INT8 tensor-core path like TensorRT; FP16 support varies by operator.
- No CUDA, TensorRT, DeepStream or NVDEC. Results measured on MPS do not predict NVIDIA performance; both are
  benchmarked separately.
- Docker on macOS cannot use the GPU, so inference runs natively during development.

## Alternatives on the Mac

- **ONNX Runtime** with the CoreML execution provider (may use the Neural Engine).
- **Core ML** export, for comparison in the benchmark (Phase 5).
