"""Starts the AI features (assistant, runbook search, VLM) beside the API and reports their real state."""

from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Any

from ai.agents.copilot import Copilot
from ai.llm import OllamaClient
from ai.rag.index import RagIndex
from ai.tools.platform import PlatformContext
from ai.vlm.describe import VlmLog
from backend.schemas.health import ComponentState, ComponentStatus

log = logging.getLogger("aerovision.ai")
ROOT = Path(__file__).resolve().parents[2]


class AiService:
    def __init__(self, llm: OllamaClient, ctx: PlatformContext, rag_cache: Path) -> None:
        self.llm = llm
        self.rag = RagIndex(ROOT, llm, rag_cache)
        ctx.rag = self.rag
        self.copilot = Copilot(llm, ctx)
        self.vlm = VlmLog(llm)
        self.state = "starting"
        self.problem: str | None = None
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._prepare, name="ai-prepare", daemon=True)
        self._thread.start()

    def _prepare(self) -> None:
        self.problem = self.llm.check()
        if self.problem:
            self.state = "unavailable"
            log.warning("ai unavailable", extra={"reason": self.problem})
            return
        try:
            self.rag.build()
        except Exception as exc:  # the assistant still answers from live tools without runbooks
            self.problem = f"Runbook index failed: {type(exc).__name__}: {exc}"[:200]
            log.exception("rag build failed")
        self.state = "ready"

    def refresh(self) -> None:
        """Re-checks the model server (it may have been started after the API)."""
        if self.state == "unavailable":
            self.start()

    def info(self) -> dict[str, Any]:
        return {
            "state": self.state,
            "problem": self.problem,
            "provider": "ollama (local)",
            "url": self.llm.base_url,
            "chat_model": self.llm.chat_model,
            "embed_model": self.llm.embed_model,
            "vision_model": self.llm.vision_model,
            "runbook_files": self.rag.files,
            "runbook_sections": self.rag.size,
        }

    def status(self) -> ComponentStatus:
        if self.state == "ready":
            return ComponentStatus(
                name="AI Assistant", state=ComponentState.HEALTHY,
                detail=f"{self.llm.chat_model} via Ollama · {self.rag.size} runbook sections",
            )  # fmt: skip
        if self.state == "starting":
            return ComponentStatus(name="AI Assistant", state=ComponentState.DEGRADED, detail="Starting")
        return ComponentStatus(
            name="AI Assistant", state=ComponentState.DOWN, detail=self.problem or "Unavailable"
        )
