"""The contract every inference backend implements (MPS, ONNX Runtime, TensorRT, CPU).

Application code depends only on ``InferenceBackend``; the concrete backend is chosen by configuration
(``AEROVISION_INFERENCE_BACKEND``), so no GPU-specific logic leaks into the pipeline. Implementations
arrive in Phase 1 (MPS/CPU) and Phase 5 (ONNX, TensorRT).
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ModelSpec:
    name: str
    path: str
    input_size: tuple[int, int]
    precision: str = "fp32"  # fp32 | fp16 | int8 (int8 needs calibration data; TensorRT only)


class InferenceBackend(ABC):
    """Loads a model once, then runs batched inference on preprocessed frames."""

    name: str

    @abstractmethod
    def load(self, spec: ModelSpec) -> None: ...

    @abstractmethod
    def infer(self, batch: Any) -> Any:
        """Run one batch (backend-native tensor/array) and return raw model outputs."""

    @abstractmethod
    def warmup(self, iterations: int = 3) -> None: ...

    @abstractmethod
    def close(self) -> None: ...
