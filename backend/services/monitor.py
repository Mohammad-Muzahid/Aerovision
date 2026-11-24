"""Watches the cameras and zones once a second: raises and clears alerts, and samples zone occupancy.

Alerts come only from measured state:
- **camera offline**: a switched-on camera has not delivered frames for ``camera_offline_after`` seconds;
- **zone over capacity**: more people than the zone's capacity for ``over_capacity_after`` seconds.

An alert clears itself once the condition has been gone for ``clear_after`` seconds (so a count hovering
around the limit does not flap) and stays in the history. Both live in memory; PostgreSQL
and Kafka take over in Phase 6.
"""

from __future__ import annotations

import logging
import threading
import time
from collections import deque
from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from backend.services.cameras import CameraManager
from cv.analytics.zones import ZoneLevel
from streaming.events import EventBus
from video.pipelines.camera import CameraState

log = logging.getLogger("aerovision.monitor")


class Severity(StrEnum):
    WARNING = "warning"
    CRITICAL = "critical"


@dataclass(frozen=True)
class Alert:
    id: str
    type: str
    severity: Severity
    title: str
    detail: str
    source_id: str  # camera or zone id
    raised_at: str
    cleared_at: str | None = None


@dataclass(frozen=True)
class OccupancySample:
    at: str  # ISO time, UTC
    zones: dict[str, int | None]  # None while the zone's camera is not live


def _iso(ts: float | None = None) -> str:
    return datetime.fromtimestamp(ts if ts is not None else time.time(), UTC).isoformat(timespec="seconds")


class Monitor:
    def __init__(
        self,
        cameras: CameraManager,
        interval: float = 1.0,
        sample_every: float = 5.0,
        history_minutes: int = 60,
        camera_offline_after: float = 10.0,
        over_capacity_after: float = 5.0,
        clear_after: float = 5.0,
        bus: EventBus | None = None,
    ) -> None:
        self._bus = bus
        self._camera_state: dict[str, str] = {}
        self._clear_after = clear_after  # hysteresis: a count hovering at the limit must not flap the alert
        self._clear_since: dict[str, float] = {}
        self._cameras = cameras
        self._interval = interval
        self._sample_every = sample_every
        self._offline_after = camera_offline_after
        self._over_after = over_capacity_after
        self._lock = threading.Lock()
        self._active: dict[str, Alert] = {}
        self._history: deque[Alert] = deque(maxlen=200)
        self._samples: deque[OccupancySample] = deque(maxlen=int(history_minutes * 60 / sample_every))
        self._down_since: dict[str, float] = {}
        self._last_sample = 0.0
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="monitor", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(2.0)

    @property
    def sample_seconds(self) -> float:
        return self._sample_every

    def alerts(self) -> tuple[list[Alert], list[Alert]]:
        """Active alerts (newest first) and the recent history including cleared ones."""
        with self._lock:
            active = sorted(self._active.values(), key=lambda a: a.raised_at, reverse=True)
            return active, list(reversed(self._history))

    def occupancy(self) -> list[OccupancySample]:
        with self._lock:
            return list(self._samples)

    def tick(self, now: float | None = None) -> None:  # noqa: PLR0912
        """One evaluation. Public so tests can drive time."""
        now = time.monotonic() if now is None else now
        floor = getattr(self._cameras, "floor", None)
        if floor is not None:
            floor.snapshot(now)  # samples the floor density grid once a second
        wanted: dict[str, Alert] = {}
        for record, pipeline in self._cameras.list():
            stats = pipeline.stats() if pipeline else None
            state = str(stats.state) if stats else "stopped"
            if self._camera_state.get(record.id) != state:
                self._camera_state[record.id] = state
                self._publish(
                    "camera_state",
                    {"camera_id": record.id, "name": record.name, "state": state,
                     "detail": stats.last_error if stats else None},
                )  # fmt: skip
            if stats is None or stats.state is not CameraState.RECONNECTING:
                self._down_since.pop(record.id, None)
                continue
            since = self._down_since.setdefault(record.id, now)
            if now - since >= self._offline_after:
                wanted[f"camera_offline:{record.id}"] = Alert(
                    id=f"camera_offline:{record.id}",
                    type="camera_offline",
                    severity=Severity.WARNING,
                    title=f"{record.name} is offline",
                    detail=stats.last_error or "No frames received",
                    source_id=record.id,
                    raised_at="",
                )
        zones = self._cameras.zones()
        for zone, zs in zones:
            if zs is None or zs.level is not ZoneLevel.OVER or zs.over_since is None:
                continue
            if now - zs.over_since >= self._over_after:
                wanted[f"zone_over:{zone.id}"] = Alert(
                    id=f"zone_over:{zone.id}",
                    type="zone_over_capacity",
                    severity=Severity.CRITICAL,
                    title=f"{zone.name} is over capacity",
                    detail=f"{zs.occupancy} people, capacity {zone.capacity}",
                    source_id=zone.id,
                    raised_at="",
                )
        with self._lock:
            for key, alert in wanted.items():
                current = self._active.get(key)
                # keep the original raise time; refresh the detail (counts change)
                self._active[key] = replace(alert, raised_at=current.raised_at if current else _iso())
                if current is None:
                    log.warning("alert raised", extra={"alert": key, "detail": alert.detail})
                    self._publish("alert", {"action": "raised", **asdict(self._active[key])})
            for key in wanted:
                self._clear_since.pop(key, None)
            for key in [k for k in self._active if k not in wanted]:
                if now - self._clear_since.setdefault(key, now) < self._clear_after:
                    continue  # condition ended, but not for long enough yet
                del self._clear_since[key]
                cleared = replace(self._active.pop(key), cleared_at=_iso())
                self._history.append(cleared)
                log.info("alert cleared", extra={"alert": key})
                self._publish("alert", {"action": "cleared", **asdict(cleared)})
            if now - self._last_sample >= self._sample_every:
                self._last_sample = now
                self._samples.append(
                    OccupancySample(at=_iso(), zones={z.id: (s.occupancy if s else None) for z, s in zones})
                )
                if zones:
                    self._publish(
                        "occupancy",
                        {"zones": [
                            {"zone_id": z.id, "name": z.name, "camera_id": z.camera_id,
                             "capacity": z.capacity, "people": s.occupancy if s else None}
                            for z, s in zones
                        ]},
                    )  # fmt: skip

    def preload(self, rows: list[dict[str, Any]]) -> None:
        """Fills the cleared-alert history from the database after a restart."""
        with self._lock:
            for r in reversed(rows):
                if r.get("cleared_at") is None:
                    continue  # an alert open at shutdown is re-raised by the next ticks if still true
                self._history.append(
                    Alert(
                        id=r["alert_id"], type=r["type"], severity=Severity(r["severity"]), title=r["title"],
                        detail=r["detail"], source_id=r["source_id"],
                        raised_at=r["raised_at"].isoformat(timespec="seconds"),
                        cleared_at=r["cleared_at"].isoformat(timespec="seconds"),
                    )
                )  # fmt: skip

    def _publish(self, topic: str, payload: dict[str, Any]) -> None:
        if self._bus is not None:
            self._bus.publish(topic, payload)

    def _run(self) -> None:
        while not self._stop.wait(self._interval):
            try:
                self.tick()
            except Exception:
                log.exception("monitor tick failed")
