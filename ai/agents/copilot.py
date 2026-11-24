"""The operations copilot: answers questions in plain language from live platform data and the runbooks.

Rules it is held to (system prompt plus code):
- facts come only from tool results; every tool call and runbook section used is returned as a citation;
- it separates what the data shows from its own suggestion;
- it is read-only: no tool can change cameras, zones or alerts;
- at most ``MAX_ROUNDS`` rounds of tool calls per question.
"""

from __future__ import annotations

import json
import logging
import threading
import time
from dataclasses import dataclass, field
from typing import Any

from ai.llm import LlmError, OllamaClient
from ai.tools.platform import TOOLS, PlatformContext

log = logging.getLogger("aerovision.copilot")
MAX_ROUNDS = 4
PROMPT_VERSION = "copilot-v1"

SYSTEM = """You are the operations copilot of AeroVision 3D, a camera analytics platform for a simulated
airport terminal (a portfolio prototype; not a real airport).

Rules:
- State facts only from tool results in this conversation. Call tools to get them; never guess numbers.
- If the tools do not have the answer, say so plainly.
- For "what should I do" questions, call search_runbooks and follow the runbook; name the runbook you used.
- Keep answers short: lead with the answer, then at most a few bullets.
- Write "Data shows:" for observed facts and "Suggestion:" for your own advice when you give advice.
- Never identify or describe individual people. IDs like P12 are anonymous.
- Times are in the terminal's local time zone when tools give one."""


@dataclass
class Citation:
    kind: str  # "tool" or "runbook"
    name: str
    detail: str


@dataclass
class Answer:
    answer: str
    citations: list[Citation] = field(default_factory=list)
    model: str = ""
    seconds: float = 0.0
    rounds: int = 0
    prompt_version: str = PROMPT_VERSION


class Copilot:
    def __init__(self, llm: OllamaClient, ctx: PlatformContext) -> None:
        self.llm = llm
        self.ctx = ctx
        self._lock = threading.Lock()  # one question at a time: the local model serves one request well

    def ask(self, question: str, history: list[dict[str, str]] | None = None) -> Answer:
        start = time.perf_counter()
        messages: list[dict[str, Any]] = [{"role": "system", "content": SYSTEM}]
        for turn in (history or [])[-6:]:
            if turn.get("role") in {"user", "assistant"} and turn.get("content"):
                messages.append({"role": turn["role"], "content": turn["content"][:2000]})
        messages.append({"role": "user", "content": question[:2000]})
        citations: list[Citation] = []
        tools = [spec for _, spec in TOOLS.values()]
        with self._lock:
            for rounds in range(1, MAX_ROUNDS + 2):
                offer_tools = rounds <= MAX_ROUNDS
                reply = self.llm.chat(messages, tools if offer_tools else None)
                calls = reply.get("tool_calls") or []
                if not calls or not offer_tools:
                    text = _strip_think(reply.get("content", "")).strip()
                    return Answer(text or "I could not produce an answer.", citations, self.llm.chat_model,
                                  round(time.perf_counter() - start, 1), rounds)  # fmt: skip
                messages.append(
                    {"role": "assistant", "content": reply.get("content", ""), "tool_calls": calls}
                )
                for call in calls:
                    fn = call.get("function", {})
                    name, args = fn.get("name", ""), fn.get("arguments") or {}
                    if isinstance(args, str):
                        try:
                            args = json.loads(args)
                        except ValueError:
                            args = {}
                    result = self._run_tool(name, args)
                    citations.extend(_cite(name, args, result))
                    messages.append(
                        {"role": "tool", "tool_name": name, "content": json.dumps(result, default=str)[:8000]}
                    )
        return Answer("I could not finish within the tool-call limit.", citations, self.llm.chat_model,
                      round(time.perf_counter() - start, 1), MAX_ROUNDS)  # fmt: skip

    def _run_tool(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        entry = TOOLS.get(name)
        if entry is None:
            return {"error": f"unknown tool {name}"}
        fn, _ = entry
        try:
            return fn(self.ctx, **{k: v for k, v in args.items() if k in {"days", "query"}})
        except Exception as exc:
            log.exception("tool failed", extra={"tool": name})
            return {"error": f"{type(exc).__name__}: {exc}"}


def _strip_think(text: str) -> str:
    while "<think>" in text and "</think>" in text:
        a, b = text.index("<think>"), text.index("</think>") + len("</think>")
        text = text[:a] + text[b:]
    return text


def _cite(name: str, args: dict[str, Any], result: dict[str, Any]) -> list[Citation]:
    if name == "search_runbooks":
        return [Citation("runbook", h["source"], h["section"]) for h in result.get("hits", [])]
    detail = ", ".join(f"{k}={v}" for k, v in args.items()) or (result.get("as_of") or "")
    return [Citation("tool", name, str(detail))]


__all__ = ["Answer", "Citation", "Copilot", "LlmError"]
