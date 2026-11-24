"""OSNet person re-identification embeddings.

The network is a compact port of OSNet from Torchreid (Kaiyang Zhou, MIT licence,
https://github.com/KaiyangZhou/deep-person-reid), reduced to what inference needs. The weights
(``osnet_x1_0`` trained on MSMT17, from https://huggingface.co/kaiyangzhou/osnet) map one person crop to a
512-number vector; crops of the same person give vectors that point in similar directions.

Reference: Zhou et al., "Omni-Scale Feature Learning for Person Re-Identification", ICCV 2019.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from inference.base.lock import INFERENCE_LOCK
from video.sources.base import Frame

INPUT_SIZE = (128, 256)  # width, height the weights were trained at
_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
_STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)


def _build(nn: Any, f: Any) -> Any:
    """Builds OSNet x1.0 (channels 64/256/384/512, two blocks per stage)."""

    class ConvLayer(nn.Module):  # type: ignore[misc]
        def __init__(self, cin: int, cout: int, k: int, stride: int, padding: int) -> None:
            super().__init__()
            self.conv = nn.Conv2d(cin, cout, k, stride=stride, padding=padding, bias=False)
            self.bn = nn.BatchNorm2d(cout)
            self.relu = nn.ReLU(inplace=True)

        def forward(self, x: Any) -> Any:
            return self.relu(self.bn(self.conv(x)))

    class Conv1x1(nn.Module):  # type: ignore[misc]
        def __init__(self, cin: int, cout: int) -> None:
            super().__init__()
            self.conv = nn.Conv2d(cin, cout, 1, bias=False)
            self.bn = nn.BatchNorm2d(cout)
            self.relu = nn.ReLU(inplace=True)

        def forward(self, x: Any) -> Any:
            return self.relu(self.bn(self.conv(x)))

    class Conv1x1Linear(nn.Module):  # type: ignore[misc]
        def __init__(self, cin: int, cout: int) -> None:
            super().__init__()
            self.conv = nn.Conv2d(cin, cout, 1, bias=False)
            self.bn = nn.BatchNorm2d(cout)

        def forward(self, x: Any) -> Any:
            return self.bn(self.conv(x))

    class LightConv3x3(nn.Module):  # type: ignore[misc]
        def __init__(self, cin: int, cout: int) -> None:
            super().__init__()
            self.conv1 = nn.Conv2d(cin, cout, 1, bias=False)
            self.conv2 = nn.Conv2d(cout, cout, 3, padding=1, bias=False, groups=cout)
            self.bn = nn.BatchNorm2d(cout)
            self.relu = nn.ReLU(inplace=True)

        def forward(self, x: Any) -> Any:
            return self.relu(self.bn(self.conv2(self.conv1(x))))

    class ChannelGate(nn.Module):  # type: ignore[misc]
        def __init__(self, c: int, reduction: int = 16) -> None:
            super().__init__()
            self.global_avgpool = nn.AdaptiveAvgPool2d(1)
            self.fc1 = nn.Conv2d(c, c // reduction, 1, bias=True)
            self.relu = nn.ReLU(inplace=True)
            self.fc2 = nn.Conv2d(c // reduction, c, 1, bias=True)
            self.gate_activation = nn.Sigmoid()

        def forward(self, x: Any) -> Any:
            g = self.gate_activation(self.fc2(self.relu(self.fc1(self.global_avgpool(x)))))
            return x * g

    class OSBlock(nn.Module):  # type: ignore[misc]
        def __init__(self, cin: int, cout: int) -> None:
            super().__init__()
            mid = cout // 4
            self.conv1 = Conv1x1(cin, mid)
            self.conv2a = LightConv3x3(mid, mid)
            self.conv2b = nn.Sequential(*[LightConv3x3(mid, mid) for _ in range(2)])
            self.conv2c = nn.Sequential(*[LightConv3x3(mid, mid) for _ in range(3)])
            self.conv2d = nn.Sequential(*[LightConv3x3(mid, mid) for _ in range(4)])
            self.gate = ChannelGate(mid)
            self.conv3 = Conv1x1Linear(mid, cout)
            self.downsample = Conv1x1Linear(cin, cout) if cin != cout else None

        def forward(self, x: Any) -> Any:
            x1 = self.conv1(x)
            x2 = sum(self.gate(b(x1)) for b in (self.conv2a, self.conv2b, self.conv2c, self.conv2d))
            identity = self.downsample(x) if self.downsample is not None else x
            return f.relu(self.conv3(x2) + identity)

    def stage(cin: int, cout: int, reduce: bool) -> Any:
        layers = [OSBlock(cin, cout), OSBlock(cout, cout)]
        if reduce:
            layers.append(nn.Sequential(Conv1x1(cout, cout), nn.AvgPool2d(2, stride=2)))
        return nn.Sequential(*layers)

    class OSNet(nn.Module):  # type: ignore[misc]
        def __init__(self) -> None:
            super().__init__()
            self.conv1 = ConvLayer(3, 64, 7, stride=2, padding=3)
            self.maxpool = nn.MaxPool2d(3, stride=2, padding=1)
            self.conv2 = stage(64, 256, reduce=True)
            self.conv3 = stage(256, 384, reduce=True)
            self.conv4 = stage(384, 512, reduce=False)
            self.conv5 = Conv1x1(512, 512)
            self.global_avgpool = nn.AdaptiveAvgPool2d(1)
            self.fc = nn.Sequential(nn.Linear(512, 512), nn.BatchNorm1d(512), nn.ReLU(inplace=True))

        def forward(self, x: Any) -> Any:
            x = self.maxpool(self.conv1(x))
            x = self.conv5(self.conv4(self.conv3(self.conv2(x))))
            return self.fc(self.global_avgpool(x).flatten(1))

    return OSNet()


class OsnetEmbedder:
    """Turns person crops (BGR uint8 arrays of any size) into L2-normalised 512-number vectors."""

    dim = 512

    def __init__(self, weights: str | Path, device: str) -> None:
        import torch  # noqa: PLC0415  needs the cv extra
        from torch import nn  # noqa: PLC0415
        from torch.nn import functional as f  # noqa: PLC0415

        self._torch = torch
        self._device = device
        model = _build(nn, f)
        state = torch.load(str(weights), map_location="cpu", weights_only=True)
        state = state.get("state_dict", state)
        state = {
            k.removeprefix("module."): v
            for k, v in state.items()
            if not k.startswith(("classifier", "module.classifier"))
        }
        missing, unexpected = model.load_state_dict(state, strict=False)
        if missing or unexpected:
            raise ValueError(
                f"Re-ID weights do not match OSNet x1.0 (missing {missing[:3]}, unexpected {unexpected[:3]})"
            )
        self._model = model.eval().to(device)

    @property
    def device(self) -> str:
        return self._device

    def embed(self, crops: list[Frame]) -> np.ndarray:
        """Returns one row per crop. An empty list gives a (0, 512) array."""
        if not crops:
            return np.zeros((0, self.dim), dtype=np.float32)
        import cv2  # noqa: PLC0415

        batch = np.stack(
            [cv2.resize(c, INPUT_SIZE, interpolation=cv2.INTER_LINEAR)[:, :, ::-1] for c in crops]
        )
        batch = (batch.astype(np.float32) / 255.0 - _MEAN) / _STD
        tensor = self._torch.from_numpy(batch.transpose(0, 3, 1, 2).copy())
        with INFERENCE_LOCK, self._torch.inference_mode():
            out = self._model(tensor.to(self._device)).float().cpu().numpy()
        norms = np.linalg.norm(out, axis=1, keepdims=True)
        result: np.ndarray = (out / np.maximum(norms, 1e-12)).astype(np.float32)
        return result
