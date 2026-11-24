"""Model performance: the model in use now, and saved benchmark runs (``make benchmark``)."""

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status

from backend.config.settings import Settings, get_settings

router = APIRouter(prefix="/models", tags=["models"])
RESULTS = Path("benchmarks/results")


def _runs() -> list[dict[str, Any]]:
    out = []
    for p in sorted(RESULTS.glob("*.json"), reverse=True):
        try:
            out.append(json.loads(p.read_text()))
        except (OSError, ValueError):
            continue
    return out


@router.get("/current")
def current(settings: Settings = Depends(get_settings)) -> dict[str, Any]:  # noqa: B008
    return {
        "detector": Path(settings.model_weights).stem,
        "image_size": settings.detection_image_size,
        "person_confidence": settings.detection_confidence,
        "luggage_confidence": settings.luggage_confidence,
        "tracker": "ByteTrack (cv/tracking/bytetrack_airport.yaml)",
        "reid": Path(settings.reid_weights).stem if settings.reid_enabled else None,
        "reid_threshold": settings.reid_threshold if settings.reid_enabled else None,
        "backend_setting": settings.inference_backend.value,
    }


@router.get("/benchmarks")
def benchmarks() -> list[dict[str, Any]]:
    """Every saved run, newest first (each holds the machine, the commit and one row per model and format)."""
    return _runs()


@router.get("/benchmarks/{run_id}")
def benchmark(run_id: str) -> dict[str, Any]:
    for run in _runs():
        if run.get("id") == run_id:
            return run
    raise HTTPException(status.HTTP_404_NOT_FOUND, "No such benchmark run")
