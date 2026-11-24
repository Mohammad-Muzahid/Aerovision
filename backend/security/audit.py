"""Append-only audit log: who changed what, and every sign-in attempt (Phase 9).

One JSON object per line in ``data/audit.log`` (owner-only). Reads return newest first. Request bodies are
never logged (they can hold passwords or camera URLs with credentials); only who, what path, and the outcome.
"""

from __future__ import annotations

import json
import os
import threading
from collections import deque
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from streaming.events import EventBus


class AuditLog:
    def __init__(self, path: Path, bus: EventBus | None = None) -> None:
        self._path = path
        self._bus = bus
        self._lock = threading.Lock()
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            os.close(os.open(path, os.O_WRONLY | os.O_CREAT, 0o600))

    def record(self, actor: str, action: str, target: str = "", detail: Any = None) -> dict[str, Any]:
        entry = {
            "at": datetime.now(UTC).isoformat(timespec="seconds"),
            "actor": actor,
            "action": action,
            "target": target,
            "detail": detail,
        }
        with self._lock, self._path.open("a") as f:
            f.write(json.dumps(entry, default=str) + "\n")
        return entry

    def list(self, limit: int = 200, actor: str | None = None) -> list[dict[str, Any]]:
        with self._lock, self._path.open() as f:
            tail: deque[str] = deque(f, maxlen=5000)
        rows = [json.loads(line) for line in reversed(tail) if line.strip()]
        if actor:
            rows = [r for r in rows if r["actor"] == actor]
        return rows[:limit]
