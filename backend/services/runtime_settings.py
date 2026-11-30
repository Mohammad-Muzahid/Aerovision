"""Settings an operator may change from the dashboard while the platform runs (Phase 8).

Only a safe subset is editable: model choice and thresholds, Re-ID link threshold, alert timings, local time
zone and the local AI models. Each change is validated, applied at once, saved to ``data/settings.json``
(owner-only) and re-applied on the next start over the values from ``.env``. Infrastructure, secrets and file
paths stay in ``.env``: they cannot be changed from a browser.

Detection changes restart the live cameras (a few seconds without video); everything else applies without
interruption.
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, Field, ValidationInfo, field_validator

from backend.config.settings import Settings

log = logging.getLogger("aerovision.settings")
MODELS_DIR = Path("models/detection")
DETECTION_FIELDS = {"model_weights", "detection_image_size", "detection_confidence", "luggage_confidence"}


class RuntimeConfig(BaseModel):
    model_weights: str
    detection_image_size: Literal[640, 800, 960, 1280]
    detection_confidence: float = Field(ge=0.05, le=0.95)
    luggage_confidence: float = Field(ge=0.05, le=0.95)
    reid_threshold: float = Field(ge=0.3, le=0.95)
    reid_threshold_low: float = Field(ge=0.2, le=0.95)
    camera_offline_after: float = Field(ge=3, le=300)
    over_capacity_after: float = Field(ge=1, le=300)
    clear_after: float = Field(ge=0, le=120)
    timezone: str
    ai_chat_model: str = Field(min_length=1, max_length=80, pattern=r"^[\w.:\-/]+$")
    ai_vision_model: str = Field(min_length=1, max_length=80, pattern=r"^[\w.:\-/]+$")
    privacy_blur: bool
    ai_brain: Literal["ollama", "claude", "codex", "gemini"] = "ollama"
    history_retention_days: int = Field(ge=1, le=3650)

    @field_validator("model_weights")
    @classmethod
    def _weights_exist(cls, v: str, info: ValidationInfo) -> str:
        # the model already in use is kept even when its file is missing (fresh install before
        # `make models`), so other settings can still change; choosing a NEW model needs its file
        if info.context and v == info.context.get("current_weights"):
            return v
        if v not in available_models():
            raise ValueError(f"{v} is not in {MODELS_DIR} (run `make models` or download it first)")
        return v

    @field_validator("timezone")
    @classmethod
    def _timezone(cls, v: str) -> str:
        try:
            ZoneInfo(v)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError(f"Unknown time zone {v}") from None
        return v


def available_models() -> list[str]:
    return sorted(str(p) for p in MODELS_DIR.glob("*.pt"))


class RuntimeSettings:
    def __init__(self, settings: Settings, monitor: Any, cameras: Any, store: Path) -> None:
        self._settings = settings
        self._monitor = monitor
        self._cameras = cameras
        self._store = store
        self.copilot: Any = None  # backend.services.ai.AiService, set by the app when AI is on

    def current(self) -> RuntimeConfig:
        s, m = self._settings, self._monitor
        return RuntimeConfig.model_construct(
            model_weights=s.model_weights, detection_image_size=s.detection_image_size,  # type: ignore[arg-type]
            detection_confidence=s.detection_confidence, luggage_confidence=s.luggage_confidence,
            reid_threshold=s.reid_threshold, reid_threshold_low=s.reid_threshold_low,
            camera_offline_after=m._offline_after,
            over_capacity_after=m._over_after, clear_after=m._clear_after, timezone=s.timezone,
            ai_chat_model=s.ai_chat_model, ai_vision_model=s.ai_vision_model, privacy_blur=s.privacy_blur,
            ai_brain=s.ai_brain,  # type: ignore[arg-type]
            history_retention_days=s.history_retention_days,
        )  # fmt: skip

    def load(self) -> None:
        if not self._store.is_file():
            return
        try:
            raw = json.loads(self._store.read_text())
            if raw.get("floor_plan") == "room":  # older versions kept one room size here; it becomes Room 1
                self._cameras.seed_layout(float(raw["room_width"]), float(raw["room_depth"]))
            saved = {**self.current().model_dump(), **raw}
            keep = {"current_weights": self._settings.model_weights}
            self._apply(RuntimeConfig.model_validate(saved, context=keep), restart=False)
        except (OSError, ValueError) as exc:
            log.error("saved settings ignored", extra={"path": str(self._store), "error": str(exc)})

    def update(self, changes: dict[str, Any]) -> tuple[RuntimeConfig, list[str]]:
        """Validates and applies ``changes``. Returns the new config and the names of fields that changed."""
        before = self.current().model_dump()
        new = RuntimeConfig.model_validate(
            {**before, **changes}, context={"current_weights": before["model_weights"]}
        )
        changed = [k for k, v in new.model_dump().items() if before[k] != v]
        self._apply(new, restart=bool(DETECTION_FIELDS & set(changed)))
        self._save(new)
        return new, changed

    def _apply(self, cfg: RuntimeConfig, restart: bool) -> None:
        s = self._settings
        live = (
            "reid_threshold", "reid_threshold_low", "timezone", "ai_chat_model", "ai_vision_model",
            "privacy_blur", "ai_brain",
        )  # fmt: skip
        for name in (*DETECTION_FIELDS, *live, "history_retention_days"):
            setattr(s, name, getattr(cfg, name))
        self._monitor._offline_after = cfg.camera_offline_after
        self._monitor._over_after = cfg.over_capacity_after
        self._monitor._clear_after = cfg.clear_after
        if self._cameras.reid is not None:
            self._cameras.reid.registry.threshold = cfg.reid_threshold
            self._cameras.reid.registry.threshold_low = min(cfg.reid_threshold_low, cfg.reid_threshold)
        copilot = self.copilot
        if copilot is not None:
            copilot.llm.chat_model, copilot.llm.vision_model = cfg.ai_chat_model, cfg.ai_vision_model
            copilot.copilot.ctx.timezone = cfg.timezone
        if restart:
            self._cameras.restart_live()

    def _save(self, cfg: RuntimeConfig) -> None:
        self._store.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._store.with_suffix(".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(json.dumps(cfg.model_dump(), indent=2) + "\n")
        tmp.replace(self._store)
