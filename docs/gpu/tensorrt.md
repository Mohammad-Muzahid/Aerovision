# NVIDIA TensorRT

> Interface prepared in Phase 5; runs only on NVIDIA hardware.

## Path

```text
PyTorch (.pt) ─► ONNX (.onnx, opset fixed) ─► TensorRT engine (.engine)  ← built on the target GPU
```

- **FP16:** default; usually the best latency/accuracy balance.
- **INT8:** needs a calibration set (representative frames from `data/processed`) and an accuracy check: an INT8
  engine is accepted only if mAP drops by less than an agreed margin (recorded per model).
- Engines are specific to GPU model and TensorRT version: build them on the deployment machine, never commit them.

## In the code

`inference/tensorrt/` implements `InferenceBackend`. It imports `tensorrt` and `pycuda`/`cuda-python` only inside
that package, so other platforms never load them. Benchmarks compare CPU, MPS, ONNX and TensorRT only where each
actually runs.
