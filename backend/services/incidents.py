"""Incidents: problems a person owns from detection to closure (Phase 9).

Lifecycle: ``open`` → ``acknowledged`` → ``resolved`` (root cause required) → ``closed``; a resolved incident
can be reopened. Every change appends to the incident's timeline with who did it.

Sources:
- an alert raised by the monitor opens an incident (one per source while it is not closed; a repeat alert is
  added to the same incident's timeline); the alert clearing is noted, but only a person resolves it;
- a VLM finding an operator *confirmed* as a concern can open one;
- an operator can open one by hand.

Stored in ``data/incidents.json`` (owner-only) and published on the event bus (topic ``incident``). No images;
evidence is references (camera, zone, alert IDs).
"""

from __future__ import annotations

import json
import os
import secrets
import threading
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any

from backend.core.files import load_or_quarantine
from streaming.events import Event, EventBus


class Status(StrEnum):
    OPEN = "open"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"
    CLOSED = "closed"


class Severity(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


ALLOWED = {
    Status.OPEN: {Status.ACKNOWLEDGED, Status.RESOLVED},
    Status.ACKNOWLEDGED: {Status.RESOLVED},
    Status.RESOLVED: {Status.CLOSED, Status.OPEN},
    Status.CLOSED: set(),
}


class IncidentError(ValueError):
    pass


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


@dataclass
class Entry:
    at: str
    actor: str
    action: str
    note: str = ""


@dataclass
class Incident:
    id: str
    title: str
    severity: Severity
    status: Status
    source: str  # "alert", "vlm" or "manual"
    source_id: str  # alert id, observation id, or ""
    created_at: str
    updated_at: str
    owner: str = ""
    root_cause: str = ""
    evidence: dict[str, str] = field(default_factory=dict)
    timeline: list[Entry] = field(default_factory=list)


def _parse_all(rows: list[dict[str, Any]]) -> list[Incident]:
    out = []
    for raw in rows:
        raw["timeline"] = [Entry(**e) for e in raw["timeline"]]
        raw["severity"], raw["status"] = Severity(raw["severity"]), Status(raw["status"])
        out.append(Incident(**raw))
    return out


class IncidentStore:
    def __init__(self, path: Path, bus: EventBus | None = None) -> None:
        self._path = path
        self._bus = bus
        self._lock = threading.Lock()
        self._items: dict[str, Incident] = {}
        empty: list[Incident] = []
        for inc in load_or_quarantine(path, _parse_all, empty):
            self._items[inc.id] = inc

    # ── reading ──────────────────────────────────────────────────────────────────────────────────────
    def list(self, status: str | None = None) -> list[Incident]:
        order = {Severity.CRITICAL: 0, Severity.HIGH: 1, Severity.MEDIUM: 2, Severity.LOW: 3}
        with self._lock:
            items = [i for i in self._items.values() if status is None or i.status == status]
        return sorted(
            items,
            key=lambda i: (i.status in {Status.RESOLVED, Status.CLOSED}, order[i.severity], i.created_at),
        )

    def get(self, incident_id: str) -> Incident:
        with self._lock:
            if incident_id not in self._items:
                raise KeyError(incident_id)
            return self._items[incident_id]

    # ── changes ──────────────────────────────────────────────────────────────────────────────────────
    def create(
        self, title: str, severity: Severity, actor: str, source: str = "manual", source_id: str = "",
        evidence: dict[str, str] | None = None, note: str = "",
    ) -> Incident:  # fmt: skip
        title = title.strip()
        if not 3 <= len(title) <= 200:  # noqa: PLR2004
            raise IncidentError("Title: 3 to 200 characters")
        now = _now()
        inc = Incident(
            id=f"INC-{secrets.token_hex(3).upper()}", title=title, severity=severity, status=Status.OPEN,
            source=source, source_id=source_id, created_at=now, updated_at=now, evidence=evidence or {},
            timeline=[Entry(now, actor, "opened", note)],
        )  # fmt: skip
        with self._lock:
            self._items[inc.id] = inc
            self._save()
        self._publish("opened", inc)
        return inc

    def transition(
        self, incident_id: str, to: Status, actor: str, note: str = "", root_cause: str = ""
    ) -> Incident:
        with self._lock:
            inc = self._items.get(incident_id)
            if inc is None:
                raise KeyError(incident_id)
            if to not in ALLOWED[inc.status]:
                raise IncidentError(f"Cannot go from {inc.status} to {to}")
            if to == Status.RESOLVED:
                if len(root_cause.strip()) < 5:  # noqa: PLR2004
                    raise IncidentError("Resolving needs a root cause (at least 5 characters)")
                inc.root_cause = root_cause.strip()[:2000]
            inc.status = to
            inc.updated_at = _now()
            inc.timeline.append(
                Entry(inc.updated_at, actor, f"status → {to.value}", (note or root_cause).strip()[:2000])
            )
            self._save()
        self._publish(to.value, inc)
        return inc

    def assign(self, incident_id: str, owner: str, actor: str) -> Incident:
        return self._edit(incident_id, actor, "assigned", owner.strip()[:80], owner=owner.strip()[:80])

    def note(self, incident_id: str, text: str, actor: str) -> Incident:
        if not text.strip():
            raise IncidentError("Note is empty")
        return self._edit(incident_id, actor, "note", text.strip()[:2000])

    # ── automatic sources ────────────────────────────────────────────────────────────────────────────
    def on_event(self, event: Event) -> None:
        """Event bus subscriber: alerts open incidents and add to their timeline."""
        if event.get("topic") != "alert":
            return
        source_id = str(event.get("id", ""))
        with self._lock:
            current = next(
                (i for i in self._items.values() if i.source_id == source_id and i.status != Status.CLOSED),
                None,
            )
        if event.get("action") == "raised":
            if current is None:
                sev = Severity.CRITICAL if event.get("severity") == "critical" else Severity.MEDIUM
                kind = "zone" if str(event.get("type", "")).startswith("zone") else "camera"
                self.create(
                    str(event.get("title", "Alert")), sev, "system", "alert", source_id,
                    {kind: str(event.get("source_id", ""))}, str(event.get("detail", "")),
                )  # fmt: skip
            else:
                self._edit(current.id, "system", "alert raised again", str(event.get("detail", "")))
        elif event.get("action") == "cleared" and current is not None:
            self._edit(
                current.id, "system", "alert cleared", "The condition ended; resolve with a root cause."
            )

    # ── helpers ──────────────────────────────────────────────────────────────────────────────────────
    def _edit(
        self, incident_id: str, actor: str, action: str, note: str, owner: str | None = None
    ) -> Incident:
        with self._lock:
            inc = self._items.get(incident_id)
            if inc is None:
                raise KeyError(incident_id)
            if inc.status == Status.CLOSED:
                raise IncidentError("The incident is closed")
            if owner is not None:
                inc.owner = owner
            inc.updated_at = _now()
            inc.timeline.append(Entry(inc.updated_at, actor, action, note))
            self._save()
        self._publish(action, inc)
        return inc

    def _publish(self, action: str, inc: Incident) -> None:
        if self._bus is not None:
            self._bus.publish(
                "incident",
                {
                    "action": action,
                    "id": inc.id,
                    "status": inc.status.value,
                    "severity": inc.severity.value,
                    "title": inc.title,
                },
            )

    def _save(self) -> None:  # caller holds the lock
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_suffix(".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(json.dumps([asdict(i) for i in self._items.values()], indent=1, default=str) + "\n")
        tmp.replace(self._path)

    def counts(self) -> dict[str, Any]:
        with self._lock:
            items = list(self._items.values())
        return {
            "active": sum(1 for i in items if i.status in {Status.OPEN, Status.ACKNOWLEDGED}),
            "critical_active": sum(
                1
                for i in items
                if i.status in {Status.OPEN, Status.ACKNOWLEDGED} and i.severity == Severity.CRITICAL
            ),
            "total": len(items),
        }
