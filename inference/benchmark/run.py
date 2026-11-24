"""Measures detection models on this machine: speed per backend, and accuracy on a small public sample.

    make benchmark                       # default matrix (see DEFAULT_*)
    .venv/bin/python -m inference.benchmark.run --models yolo26n yolo26s --sizes 640 --formats torch coreml

For every model x input size x format it exports the model if needed (Ultralytics export), runs the same
frames through ``predict`` and records wall time per frame (pre-processing, inference and post-processing,
which is what a camera pays). With ``--accuracy`` it also validates on COCO128 for the four airport classes.

Caveat recorded in every result: COCO128 is 128 images from COCO *train2017*, which these models were
trained on, so its accuracy is optimistic. It compares formats and sizes with each other; it is not a claim.

Formats that cannot run here (TensorRT without an NVIDIA GPU, Core ML off macOS) are recorded as skipped with
the reason, never estimated. Results go to ``benchmarks/results/<timestamp>.json``.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import statistics
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "benchmarks" / "results"
MODELS = ROOT / "models" / "detection"
CLASSES = {0: "person", 24: "backpack", 26: "handbag", 28: "suitcase"}
DEFAULT_MODELS = ["yolo26n", "yolo26s", "yolo26m"]
DEFAULT_SIZES = [640, 960]
DEFAULT_FORMATS = ["torch-mps", "torch-cpu", "onnx", "coreml", "tensorrt"]
COCO128_CAVEAT = (
    "COCO128 is part of COCO train2017, which these models were trained on: accuracy is optimistic."
)

# Ultralytics keeps its settings and dataset folder in a project-local directory, not the user's home
os.environ.setdefault("YOLO_CONFIG_DIR", str(ROOT / ".ultralytics"))
os.environ.setdefault("YOLO_AUTOINSTALL", "False")


def _git_commit() -> str | None:
    try:
        out = subprocess.run(
            ["/usr/bin/git", "rev-parse", "--short", "HEAD"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return None
    return out.stdout.strip() or None


def machine() -> dict[str, Any]:
    import torch  # noqa: PLC0415
    import ultralytics  # noqa: PLC0415

    chip = None
    if sys.platform == "darwin":
        try:
            chip = subprocess.run(
                ["/usr/sbin/system_profiler", "SPHardwareDataType"],
                capture_output=True,
                text=True,
                check=False,
            ).stdout
            chip = next((line.split(":", 1)[1].strip() for line in chip.splitlines() if "Chip" in line), None)
        except OSError:
            chip = None
    return {
        "system": platform.system(),
        "machine": platform.machine(),
        "chip": chip,
        "python": platform.python_version(),
        "torch": torch.__version__,
        "ultralytics": ultralytics.__version__,
        "mps": bool(torch.backends.mps.is_available()),
        "cuda": bool(torch.cuda.is_available()),
    }


def _skip_reason(fmt: str) -> str | None:
    import torch  # noqa: PLC0415

    if fmt == "torch-mps" and not torch.backends.mps.is_available():
        return "Apple MPS is not available on this machine"
    if fmt == "coreml" and sys.platform != "darwin":
        return "Core ML runs only on macOS"
    if fmt == "tensorrt" and not torch.cuda.is_available():
        return "TensorRT needs an NVIDIA GPU with CUDA; none on this machine"
    if fmt == "onnx":
        try:
            import onnxruntime  # noqa: F401, PLC0415
        except ImportError:
            return "onnxruntime is not installed (uv sync --extra bench)"
    return None


def _weights(model: str, fmt: str, size: int) -> tuple[str, float | None]:
    """Path to load for this format, exporting first when needed. Returns (path, export seconds)."""
    from ultralytics import YOLO  # type: ignore[attr-defined]  # noqa: PLC0415

    pt = MODELS / f"{model}.pt"
    if not pt.is_file():
        raise FileNotFoundError(f"{pt} is missing; run `make models` or download it")
    if fmt.startswith("torch"):
        return str(pt), None
    suffix = {"onnx": ".onnx", "coreml": ".mlpackage", "tensorrt": ".engine"}[fmt]
    target = MODELS / "exports" / f"{model}-{size}{suffix}"
    if target.exists():
        return str(target), None
    target.parent.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()
    kwargs: dict[str, Any] = {
        "format": {"onnx": "onnx", "coreml": "coreml", "tensorrt": "engine"}[fmt],
        "imgsz": size,
    }
    if fmt == "tensorrt":
        kwargs["half"] = True
    out = Path(YOLO(str(pt)).export(**kwargs))
    seconds = time.perf_counter() - start
    out.rename(target)
    return str(target), round(seconds, 1)


def _frames(n: int) -> list[Any]:
    import cv2  # noqa: PLC0415

    images = sorted((ROOT / "data" / "datasets" / "coco128" / "images" / "train2017").glob("*.jpg"))
    if not images:
        import ultralytics  # noqa: PLC0415

        assets = Path(ultralytics.__file__).parent / "assets"
        images = sorted(assets.glob("*.jpg"))
    frames: list[Any] = [cv2.resize(cv2.imread(str(p)), (1280, 720)) for p in images]  # type: ignore[arg-type]
    return [frames[i % len(frames)] for i in range(n)]


def _device(fmt: str) -> str:
    return {"torch-mps": "mps", "torch-cpu": "cpu", "tensorrt": "cuda:0"}.get(fmt, "cpu")


def measure(model: str, fmt: str, size: int, frames: list[Any], accuracy: bool) -> dict[str, Any]:
    from ultralytics import YOLO  # type: ignore[attr-defined]  # noqa: PLC0415

    row: dict[str, Any] = {"model": model, "format": fmt, "image_size": size, "device": _device(fmt)}
    reason = _skip_reason(fmt)
    if reason:
        return {**row, "status": "skipped", "reason": reason}
    try:
        path, export_s = _weights(model, fmt, size)
        yolo = YOLO(path, task="detect")
        kwargs: dict[str, Any] = {
            "imgsz": size,
            "device": _device(fmt),
            "classes": list(CLASSES),
            "conf": 0.25,
            "verbose": False,
        }
        for f in frames[:5]:  # warm-up: first calls compile kernels and allocate memory
            yolo.predict(f, **kwargs)
        times = []
        for f in frames:
            t0 = time.perf_counter()
            yolo.predict(f, **kwargs)
            times.append((time.perf_counter() - t0) * 1000)
        times.sort()
        row |= {
            "status": "ok",
            "frames": len(times),
            "latency_ms": {
                "median": round(statistics.median(times), 2),
                "p90": round(times[int(len(times) * 0.9) - 1], 2),
                "mean": round(statistics.fmean(times), 2),
            },
            "fps": round(1000 / statistics.median(times), 1),
            "export_seconds": export_s,
            "weights": Path(path).name,
        }
        if accuracy:
            row["accuracy"] = _accuracy(yolo, size, _device(fmt))
    except Exception as exc:  # recorded, so one broken format does not lose the rest of the run
        row |= {"status": "failed", "reason": f"{type(exc).__name__}: {exc}"[:400]}
    return row


def _dataset_yaml() -> str:
    """COCO128's Ultralytics config with an absolute path, so the images land in data/datasets/coco128."""
    import ultralytics  # noqa: PLC0415

    source = Path(ultralytics.__file__).parent / "cfg" / "datasets" / "coco128.yaml"
    target = ROOT / "data" / "datasets" / "coco128.yaml"
    target.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        f"path: {ROOT / 'data' / 'datasets' / 'coco128'}" if line.startswith("path:") else line
        for line in source.read_text().splitlines()
    ]
    target.write_text("\n".join(lines) + "\n")
    return str(target)


def _accuracy(yolo: Any, size: int, device: str) -> dict[str, Any]:
    r = yolo.val(
        data=_dataset_yaml(),
        project=str(ROOT / ".ultralytics" / "runs"),
        imgsz=size,
        device=device,
        classes=list(CLASSES),
        batch=1,
        plots=False,
        verbose=False,
    )
    per_class = {}
    for i, c in enumerate(r.ap_class_index):
        if int(c) in CLASSES:
            per_class[CLASSES[int(c)]] = {
                "ap50": round(float(r.box.ap50[i]), 3),
                "recall": round(float(r.box.r[i]), 3),
            }
    return {
        "dataset": "coco128",
        "caveat": COCO128_CAVEAT,
        "classes": per_class,
        "map50": round(float(r.box.map50), 3),
    }


def main(argv: list[str] | None = None) -> Path:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--models", nargs="+", default=DEFAULT_MODELS)
    ap.add_argument("--sizes", nargs="+", type=int, default=DEFAULT_SIZES)
    ap.add_argument("--formats", nargs="+", default=DEFAULT_FORMATS, choices=DEFAULT_FORMATS)
    ap.add_argument("--frames", type=int, default=60)
    ap.add_argument("--accuracy", action="store_true", help="also validate on COCO128 (downloads ~7 MB once)")
    args = ap.parse_args(argv)

    started = datetime.now(UTC)
    frames = _frames(args.frames)
    rows = []
    for model in args.models:
        for size in args.sizes:
            for fmt in args.formats:
                row = measure(model, fmt, size, frames, args.accuracy)
                rows.append(row)
                lat = row.get("latency_ms", {}).get("median")
                print(
                    f"{model:8} {size:5} {fmt:10} {row['status']:8} {lat if lat else row.get('reason', '')}",
                    flush=True,
                )
    result = {
        "id": started.strftime("%Y%m%dT%H%M%SZ"),
        "started_at": started.isoformat(timespec="seconds"),
        "finished_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "commit": _git_commit(),
        "machine": machine(),
        "frames": args.frames,
        "frame_size": [1280, 720],
        "note": "Wall time per frame for predict(): pre-processing + inference + post-processing, batch 1.",
        "runs": rows,
    }
    RESULTS.mkdir(parents=True, exist_ok=True)
    out = RESULTS / f"{result['id']}.json"
    out.write_text(json.dumps(result, indent=2) + "\n")
    print(f"Saved {out.relative_to(ROOT)}")
    return out


if __name__ == "__main__":
    main()
