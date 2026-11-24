"""Scene descriptions from a vision-language model (VLM), always marked for human review.

A still image from a camera goes to the local VLM with a fixed prompt that asks for a short summary and a list
of operational observations (crowding, unattended bags, blocked walkways, spills, closed desks). The model's
JSON is parsed defensively; anything it says is stored as *needs review* and is never turned into an alert
automatically. An operator confirms or dismisses each finding.

The prompt forbids describing anyone's identity, face, ethnicity, age, or anything that identifies them.
Findings are kept in memory only (last ``KEEP``).
"""

from __future__ import annotations

import json
import secrets
import threading
import time
from collections import deque
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import Any, Protocol

KEEP = 100
PROMPT_VERSION = "vlm-v1"
PROMPT = """You are reviewing one still image from an airport terminal camera for operations staff.
Reply with JSON only, in this shape:
{"summary": "<one sentence about the scene>",
 "people_estimate": <integer or null>,
 "observations": [{"what": "<short finding>", "concern": <true|false>}]}
Report only operational things you can actually see: how crowded it is, queues, luggage left alone,
blocked walkways or exits, spills or obstacles, closed desks or gates. Use at most 5 observations.
Never describe a person's face, identity, ethnicity, age, gender or anything that could identify them.
If the image is unclear, say so in the summary and return no observations."""


class VisionModel(Protocol):
    vision_model: str

    def vision(self, prompt: str, jpeg: bytes) -> str: ...


@dataclass(frozen=True)
class Finding:
    what: str
    concern: bool


@dataclass(frozen=True)
class Observation:
    id: str
    camera_id: str
    camera_name: str
    at: str
    summary: str
    people_estimate: int | None
    findings: list[Finding]
    model: str
    seconds: float
    review: str = "needs_review"  # needs_review, confirmed, dismissed
    reviewed_at: str | None = None
    prompt_version: str = PROMPT_VERSION
    raw_ok: bool = True  # False when the model's reply was not valid JSON
    extra: dict[str, Any] = field(default_factory=dict)


def parse(text: str) -> tuple[str, int | None, list[Finding], bool]:
    try:
        data = json.loads(text)
        if not isinstance(data, dict):
            raise ValueError("not an object")
    except ValueError:
        return (text.strip()[:300] or "The model returned no description.", None, [], False)
    people = data.get("people_estimate")
    people = int(people) if isinstance(people, (int, float)) and people >= 0 else None
    findings = [
        Finding(str(o.get("what", "")).strip()[:200], bool(o.get("concern", False)))
        for o in (data.get("observations") or [])[:5]
        if isinstance(o, dict) and str(o.get("what", "")).strip()
    ]
    return (str(data.get("summary", "")).strip()[:300] or "No summary.", people, findings, True)


class VlmLog:
    def __init__(self, model: VisionModel) -> None:
        self._model = model
        self._items: deque[Observation] = deque(maxlen=KEEP)
        self._lock = threading.Lock()
        self._busy = threading.Lock()

    def describe(self, camera_id: str, camera_name: str, jpeg: bytes) -> Observation:
        with self._busy:  # one image at a time
            start = time.perf_counter()
            text = self._model.vision(PROMPT, jpeg)
            seconds = round(time.perf_counter() - start, 1)
        summary, people, findings, ok = parse(text)
        obs = Observation(
            id=secrets.token_hex(4), camera_id=camera_id, camera_name=camera_name,
            at=datetime.now(UTC).isoformat(timespec="seconds"), summary=summary, people_estimate=people,
            findings=findings, model=self._model.vision_model, seconds=seconds, raw_ok=ok,
        )  # fmt: skip
        with self._lock:
            self._items.appendleft(obs)
        return obs

    def list(self) -> list[Observation]:
        with self._lock:
            return list(self._items)

    def review(self, obs_id: str, decision: str) -> Observation:
        if decision not in {"confirmed", "dismissed"}:
            raise ValueError("decision must be confirmed or dismissed")
        with self._lock:
            for i, o in enumerate(self._items):
                if o.id == obs_id:
                    updated = replace(
                        o, review=decision, reviewed_at=datetime.now(UTC).isoformat(timespec="seconds")
                    )
                    self._items[i] = updated
                    return updated
        raise KeyError(obs_id)
