"""Local language, embedding and vision models through Ollama (https://ollama.com).

Everything runs on this machine: no prompt, camera frame or answer leaves it, and nothing costs money.
Models (set in settings): a chat model with tool calling (default ``qwen3:14b``), an embedding model for RAG
(``nomic-embed-text``) and a vision-language model (``qwen2.5vl:3b``). ``make ai`` pulls them.
"""

from __future__ import annotations

import base64
from typing import Any

import httpx
import numpy as np

CHAT_TIMEOUT = 180.0


class LlmError(RuntimeError):
    pass


class OllamaClient:
    def __init__(self, base_url: str, chat_model: str, embed_model: str, vision_model: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.chat_model = chat_model
        self.embed_model = embed_model
        self.vision_model = vision_model
        self._http = httpx.Client(base_url=self.base_url, timeout=httpx.Timeout(CHAT_TIMEOUT, connect=2.0))

    def check(self) -> str | None:
        """None when the server is up and every model is pulled, else what is missing and how to fix it."""
        try:
            tags = self._http.get("/api/tags", timeout=2.0).json()
        except (httpx.HTTPError, ValueError):
            return f"Ollama is not running at {self.base_url}. Start it with `ollama serve`."
        have = {m["name"] for m in tags.get("models", [])} | {
            m["name"].removesuffix(":latest") for m in tags.get("models", [])
        }
        missing = [m for m in (self.chat_model, self.embed_model, self.vision_model) if m not in have]
        if missing:
            return f"Models not pulled: {', '.join(missing)}. Run `make ai`."
        return None

    def chat(
        self, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "model": self.chat_model,
            "messages": messages,
            "stream": False,
            "think": False,  # qwen3: answer directly; tool results carry the facts
            "options": {"temperature": 0.1},
        }
        if tools:
            body["tools"] = tools
        data = self._post("/api/chat", body)
        message: dict[str, Any] = data.get("message", {})
        return message

    def embed(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, 0), dtype=np.float32)
        data = self._post("/api/embed", {"model": self.embed_model, "input": texts})
        vectors = np.asarray(data["embeddings"], dtype=np.float32)
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        result: np.ndarray = vectors / np.maximum(norms, 1e-12)
        return result

    def vision(self, prompt: str, jpeg: bytes) -> str:
        data = self._post(
            "/api/chat",
            {
                "model": self.vision_model,
                "stream": False,
                "format": "json",
                "options": {"temperature": 0.1},
                "messages": [
                    {"role": "user", "content": prompt, "images": [base64.b64encode(jpeg).decode()]}
                ],
            },
        )
        return str(data.get("message", {}).get("content", ""))

    def _post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        try:
            r = self._http.post(path, json=body)
        except httpx.HTTPError as exc:
            raise LlmError(f"Ollama request failed: {type(exc).__name__}: {exc}") from None
        if r.status_code != 200:  # noqa: PLR2004
            raise LlmError(f"Ollama answered {r.status_code}: {r.text[:200]}")
        out: dict[str, Any] = r.json()
        return out

    def close(self) -> None:
        self._http.close()
