"""TensorRT backend for NVIDIA GPUs (Jetson or data-centre cards).

Engines are built on the target GPU from the ONNX export (``yolo export format=engine half=True`` or
``make benchmark ARGS="--formats tensorrt"``), never committed. ``tensorrt`` and CUDA are imported only inside
``load``, so this module imports fine on a Mac and reports clearly that it cannot run there.

Not exercised on the development Mac (no NVIDIA GPU); the benchmark records TensorRT as skipped.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from inference.base.backend import InferenceBackend, ModelSpec
from inference.base.device import BackendUnavailableError


class TensorRTBackend(InferenceBackend):
    name = "tensorrt"

    def __init__(self) -> None:
        self._model: Any = None

    def load(self, spec: ModelSpec) -> None:
        try:
            import torch  # noqa: PLC0415

            if not torch.cuda.is_available():
                raise BackendUnavailableError(
                    "TensorRT needs an NVIDIA GPU with CUDA; none is available here"
                )
            import tensorrt  # type: ignore[import-not-found]  # noqa: F401, PLC0415
        except ImportError as exc:
            raise BackendUnavailableError(f"TensorRT is not installed: {exc}") from None
        if Path(spec.path).suffix != ".engine":
            raise BackendUnavailableError(f"{spec.path} is not a TensorRT engine (.engine)")
        from ultralytics import YOLO  # type: ignore[attr-defined]  # noqa: PLC0415

        self._model = YOLO(spec.path, task="detect")
        self._spec = spec

    def infer(self, batch: Any) -> Any:
        if self._model is None:
            raise RuntimeError("load() first")
        return self._model.predict(
            batch, imgsz=self._spec.input_size[0], device="cuda:0", half=True, verbose=False
        )

    def warmup(self, iterations: int = 3) -> None:
        import numpy as np  # noqa: PLC0415

        frame = np.zeros((self._spec.input_size[1], self._spec.input_size[0], 3), dtype=np.uint8)
        for _ in range(iterations):
            self.infer(frame)

    def close(self) -> None:
        self._model = None
