"""3D scan of a room from one camera still (3D Spatial View, option B).

A monocular depth model (Depth Anything V2 Metric Indoor Small, Apache-2.0, trained on indoor scenes)
estimates how far each pixel is, in metres. Each pixel is placed in 3D with a pinhole camera model using the
camera's horizontal field of view, and the cloud is thinned to a few thousand coloured points for the browser.

What it is and is not:
- an estimate from one picture, not a laser scan: no exact measurements, and glass, mirrors, screens and dark
  corners come out wrong; accuracy on this camera has not been measured;
- the picture is the one the dashboard shows (faces pixelated when that setting is on, no boxes drawn);
- nothing is stored: the cloud is computed when asked and sent to the browser only.

Weights: ``make depth`` (models/depth/metric-indoor-small). Without them, or without ``transformers``
(``uv sync --extra depth``), the scan explains what is missing instead.
"""

from __future__ import annotations

import logging
import math
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from inference.base.lock import INFERENCE_LOCK

log = logging.getLogger(__name__)
WEIGHTS = Path("models/depth/metric-indoor-small")
INPUT_WIDTH = 518  # the model's native size; detail beyond this is not used
MAX_POINTS_SIDE = 160  # points across: 160 x 120 ≈ 19 000 points for a 4:3 image
MAX_DEPTH = 12.0  # metres; further estimates are unreliable indoors and dropped


class DepthUnavailableError(RuntimeError):
    pass


@dataclass(frozen=True)
class Scan:
    width: int  # points across and down (before invalid ones were dropped)
    height: int
    fov_deg: float
    points: list[float]  # x, y, z per point, metres: x right, y up, z away from the camera
    colours: list[int]  # r, g, b per point, 0-255
    depth_min: float
    depth_max: float
    seconds: float
    model: str = "Depth Anything V2 Metric Indoor Small"


def back_project(depth: np.ndarray, fov_deg: float) -> np.ndarray:
    """Pixel depths (h x w, metres) to 3D points (h x w x 3) for a pinhole camera of this horizontal FOV."""
    h, w = depth.shape
    f = (w / 2) / math.tan(math.radians(fov_deg) / 2)
    u, v = np.meshgrid(np.arange(w) - (w - 1) / 2, np.arange(h) - (h - 1) / 2)
    return np.stack([u * depth / f, -v * depth / f, depth], axis=-1)


def thin(image: np.ndarray, depth: np.ndarray, side: int = MAX_POINTS_SIDE) -> tuple[np.ndarray, np.ndarray]:
    """Resize colour and depth to at most ``side`` points across (area average keeps edges calm)."""
    import cv2  # noqa: PLC0415

    h, w = depth.shape
    if w > side:
        size = (side, max(1, round(h * side / w)))
        depth = cv2.resize(depth, size, interpolation=cv2.INTER_AREA)
        image = cv2.resize(image, size, interpolation=cv2.INTER_AREA)
    return image, depth


class DepthScanner:
    def __init__(self, weights: Path = WEIGHTS) -> None:
        self._weights = weights
        self._model: Any = None
        self._processor: Any = None
        self._lock = threading.Lock()

    def _load(self, device: str) -> None:
        with self._lock:
            if self._model is not None:
                return
            if not (self._weights / "model.safetensors").is_file():
                raise DepthUnavailableError(
                    "The depth model is not downloaded yet. Run `make depth` (about 100 MB)."
                )
            try:
                from transformers import AutoImageProcessor, AutoModelForDepthEstimation  # noqa: PLC0415
            except ImportError:
                raise DepthUnavailableError(
                    "The depth package is not installed. Run `uv sync --extra cv --extra depth`."
                ) from None
            self._processor = AutoImageProcessor.from_pretrained(str(self._weights))  # type: ignore[no-untyped-call,unused-ignore]
            self._model = AutoModelForDepthEstimation.from_pretrained(str(self._weights)).to(device).eval()
            log.info("depth model loaded", extra={"device": device})

    def scan(self, jpeg: bytes, fov_deg: float, device: str = "cpu") -> Scan:
        import time  # noqa: PLC0415

        import cv2  # noqa: PLC0415
        import torch  # noqa: PLC0415

        start = time.perf_counter()
        self._load(device)
        bgr = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR)
        if bgr is None:
            raise DepthUnavailableError("The camera image could not be read.")
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        h, w = rgb.shape[:2]
        if w > INPUT_WIDTH:
            rgb = cv2.resize(rgb, (INPUT_WIDTH, round(h * INPUT_WIDTH / w)), interpolation=cv2.INTER_AREA)
        inputs = self._processor(images=rgb, return_tensors="pt").to(device)
        with INFERENCE_LOCK, torch.no_grad():
            out = self._model(**inputs).predicted_depth  # 1 x H' x W', metres
            depth_t = torch.nn.functional.interpolate(out[:, None], size=rgb.shape[:2], mode="bicubic")[0, 0]
        depth = depth_t.float().cpu().numpy()
        image, depth = thin(rgb, depth)
        pts = back_project(depth, fov_deg).reshape(-1, 3)
        cols = image.reshape(-1, 3)
        keep = np.isfinite(pts).all(axis=1) & (pts[:, 2] > 0.1) & (pts[:, 2] < MAX_DEPTH)  # noqa: PLR2004
        pts, cols = pts[keep], cols[keep]
        return Scan(
            width=depth.shape[1], height=depth.shape[0], fov_deg=fov_deg,
            points=np.round(pts, 3).ravel().tolist(), colours=cols.astype(np.uint8).ravel().tolist(),
            depth_min=round(float(pts[:, 2].min()), 2) if len(pts) else 0.0,
            depth_max=round(float(pts[:, 2].max()), 2) if len(pts) else 0.0,
            seconds=round(time.perf_counter() - start, 2),
        )  # fmt: skip


SCANNER = DepthScanner()
