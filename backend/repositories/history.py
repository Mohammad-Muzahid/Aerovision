"""PostgreSQL history: alerts, zone occupancy, camera state changes and Re-ID handovers.

The store subscribes to the event bus, so the pipeline never waits for the database: events are queued
and a writer thread inserts them in small batches. If the database is down, events are dropped (counted)
rather than slowing video. Tables are created on start (``metadata.create_all``); a ``schema_version`` row
records the layout for later migrations.

Only operational aggregates are stored: zone counts, alert texts, camera states, camera-to-camera times.
No images, embeddings, track positions or anything that identifies a person.
"""

from __future__ import annotations

import logging
import queue
import threading
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import (
    Column,
    DateTime,
    Float,
    Index,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    create_engine,
    delete,
    func,
    insert,
    select,
    text,
    update,
)
from sqlalchemy.engine import Engine

from streaming.events import Event

log = logging.getLogger("aerovision.history")
SCHEMA_VERSION = 1
PURGE_EVERY_SECONDS = 3600

metadata = MetaData()

schema_version = Table("schema_version", metadata, Column("version", Integer, primary_key=True))

alerts = Table(
    "alerts",
    metadata,
    Column("pk", Integer, primary_key=True, autoincrement=True),
    Column("alert_id", String(120), nullable=False, index=True),
    Column("type", String(40), nullable=False),
    Column("severity", String(16), nullable=False),
    Column("title", Text, nullable=False),
    Column("detail", Text, nullable=False),
    Column("source_id", String(64), nullable=False),
    Column("raised_at", DateTime(timezone=True), nullable=False, index=True),
    Column("cleared_at", DateTime(timezone=True)),
)

occupancy = Table(
    "zone_occupancy",
    metadata,
    Column("pk", Integer, primary_key=True, autoincrement=True),
    Column("zone_id", String(64), nullable=False),
    Column("zone_name", Text, nullable=False),
    Column("camera_id", String(64), nullable=False),
    Column("at", DateTime(timezone=True), nullable=False),
    Column("people", Integer, nullable=False),
    Column("capacity", Integer),
)

camera_states = Table(
    "camera_states",
    metadata,
    Column("pk", Integer, primary_key=True, autoincrement=True),
    Column("camera_id", String(64), nullable=False, index=True),
    Column("at", DateTime(timezone=True), nullable=False),
    Column("state", String(20), nullable=False),
    Column("detail", Text),
)

handovers = Table(
    "reid_handovers",
    metadata,
    Column("pk", Integer, primary_key=True, autoincrement=True),
    Column("from_camera", String(64), nullable=False),
    Column("to_camera", String(64), nullable=False),
    Column("at", DateTime(timezone=True), nullable=False),
    Column("transit_seconds", Float),
)


Index("ix_occupancy_zone_at", occupancy.c.zone_id, occupancy.c.at)


def _ts(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


class HistoryStore:
    def __init__(self, url: str, queue_size: int = 5000) -> None:
        self.url = url
        self.engine: Engine = create_engine(
            url, pool_pre_ping=True, pool_size=3, connect_args={"connect_timeout": 3}
        )
        self._queue: queue.Queue[Event] = queue.Queue(maxsize=queue_size)
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.written = 0
        self.dropped = 0
        self.last_error: str | None = None
        self.retention_days: Callable[[], int] = lambda: 30
        self.purged = 0
        self._last_purge = 0.0

    # ── lifecycle ────────────────────────────────────────────────────────────────────────────────────
    def start(self) -> None:
        metadata.create_all(self.engine)
        with self.engine.begin() as c:
            if c.execute(select(func.count()).select_from(schema_version)).scalar_one() == 0:
                c.execute(insert(schema_version).values(version=SCHEMA_VERSION))
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="history-writer", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(3.0)
        self.engine.dispose()

    def check(self) -> str | None:
        try:
            with self.engine.connect() as c:
                c.execute(text("select 1"))
        except Exception as exc:
            return f"{type(exc).__name__}: {str(exc).splitlines()[0]}"[:200]
        return None

    # ── writing (event bus subscriber) ───────────────────────────────────────────────────────────────
    def on_event(self, event: Event) -> None:
        try:
            self._queue.put_nowait(event)
        except queue.Full:
            self.dropped += 1

    def flush(self, timeout: float = 3.0) -> None:
        """Waits until queued events are written (tests and shutdown)."""
        end = datetime.now(UTC) + timedelta(seconds=timeout)
        while not self._queue.empty() and datetime.now(UTC) < end:
            self._stop.wait(0.02)
        self._stop.wait(0.05)

    def purge(self) -> int:
        """Deletes rows older than the retention period. Returns how many went."""
        cutoff = datetime.now(UTC) - timedelta(days=self.retention_days())
        deleted = 0
        with self.engine.begin() as c:
            for table, col in ((occupancy, occupancy.c.at), (camera_states, camera_states.c.at),
                               (handovers, handovers.c.at), (alerts, alerts.c.raised_at)):  # fmt: skip
                deleted += c.execute(delete(table).where(col < cutoff)).rowcount or 0
        self.purged += deleted
        return deleted

    def _run(self) -> None:
        while not self._stop.is_set() or not self._queue.empty():
            if time.monotonic() - self._last_purge > PURGE_EVERY_SECONDS:
                self._last_purge = time.monotonic()
                try:
                    self.purge()
                except Exception:
                    log.exception("history purge failed")
            try:
                batch = [self._queue.get(timeout=0.5)]
            except queue.Empty:
                continue
            while len(batch) < 200:  # noqa: PLR2004
                try:
                    batch.append(self._queue.get_nowait())
                except queue.Empty:
                    break
            try:
                with self.engine.begin() as c:
                    for e in batch:
                        self._write(c, e)
                self.written += len(batch)
                self.last_error = None
            except Exception as exc:
                self.dropped += len(batch)
                self.last_error = f"{type(exc).__name__}: {str(exc).splitlines()[0]}"[:200]
                log.warning("history write failed", extra={"error": self.last_error, "events": len(batch)})

    @staticmethod
    def _write(c: Any, e: Event) -> None:
        topic = e["topic"]
        if topic == "alert" and e.get("action") == "raised":
            c.execute(
                insert(alerts).values(
                    alert_id=e["id"], type=e["type"], severity=e["severity"], title=e["title"],
                    detail=e["detail"], source_id=e["source_id"], raised_at=_ts(e["raised_at"]),
                )
            )  # fmt: skip
        elif topic == "alert" and e.get("action") == "cleared":
            open_row = (
                select(func.max(alerts.c.pk))
                .where(alerts.c.alert_id == e["id"], alerts.c.cleared_at.is_(None))
                .scalar_subquery()
            )
            c.execute(update(alerts).where(alerts.c.pk == open_row).values(cleared_at=_ts(e["cleared_at"])))
        elif topic == "occupancy":
            rows = [
                {"zone_id": z["zone_id"], "zone_name": z["name"], "camera_id": z["camera_id"],
                 "at": _ts(e["at"]), "people": z["people"], "capacity": z.get("capacity")}
                for z in e["zones"] if z.get("people") is not None
            ]  # fmt: skip
            if rows:
                c.execute(insert(occupancy), rows)
        elif topic == "camera_state":
            c.execute(
                insert(camera_states).values(
                    camera_id=e["camera_id"], at=_ts(e["at"]), state=e["state"], detail=e.get("detail")
                )
            )
        elif topic == "reid_handover":
            c.execute(
                insert(handovers).values(
                    from_camera=e["from_camera"], to_camera=e["to_camera"], at=_ts(e["at"]),
                    transit_seconds=e.get("transit_seconds"),
                )
            )  # fmt: skip

    # ── reading ──────────────────────────────────────────────────────────────────────────────────────
    def recent_alerts(self, limit: int = 200) -> list[dict[str, Any]]:
        with self.engine.connect() as c:
            rows = c.execute(select(alerts).order_by(alerts.c.raised_at.desc()).limit(limit)).mappings().all()
        return [dict(r) for r in rows]

    def occupancy_series(self, since: datetime, bucket: str = "hour") -> list[dict[str, Any]]:
        """Mean and peak people per zone per bucket (``minute``, ``hour`` or ``day``)."""
        b = func.date_trunc(bucket, occupancy.c.at).label("bucket")
        q = (
            select(
                occupancy.c.zone_id, func.max(occupancy.c.zone_name).label("zone_name"), b,
                func.avg(occupancy.c.people).label("mean"), func.max(occupancy.c.people).label("peak"),
                func.max(occupancy.c.capacity).label("capacity"), func.count().label("samples"),
            )
            .where(occupancy.c.at >= since)
            .group_by(occupancy.c.zone_id, b)
            .order_by(b)
        )  # fmt: skip
        with self.engine.connect() as c:
            return [dict(r) for r in c.execute(q).mappings().all()]

    def hour_of_day(self, since: datetime, tz: str) -> list[dict[str, Any]]:
        """Mean people per zone for each hour of the day (local time ``tz``), across the period."""
        hour = func.extract("hour", func.timezone(tz, occupancy.c.at)).label("hour")
        q = (
            select(occupancy.c.zone_id, func.max(occupancy.c.zone_name).label("zone_name"), hour,
                   func.avg(occupancy.c.people).label("mean"), func.max(occupancy.c.people).label("peak"))
            .where(occupancy.c.at >= since)
            .group_by(occupancy.c.zone_id, hour)
            .order_by(hour)
        )  # fmt: skip
        with self.engine.connect() as c:
            return [dict(r) for r in c.execute(q).mappings().all()]

    def alerts_per_day(self, since: datetime, tz: str) -> list[dict[str, Any]]:
        day = func.date(func.timezone(tz, alerts.c.raised_at)).label("day")
        q = (
            select(day, alerts.c.type, func.count().label("count"))
            .where(alerts.c.raised_at >= since)
            .group_by(day, alerts.c.type)
            .order_by(day)
        )
        with self.engine.connect() as c:
            return [dict(r) for r in c.execute(q).mappings().all()]

    def handover_totals(self, since: datetime) -> list[dict[str, Any]]:
        q = (
            select(handovers.c.from_camera, handovers.c.to_camera, func.count().label("count"),
                   func.avg(handovers.c.transit_seconds).label("mean_transit_seconds"))
            .where(handovers.c.at >= since)
            .group_by(handovers.c.from_camera, handovers.c.to_camera)
        )  # fmt: skip
        with self.engine.connect() as c:
            return [dict(r) for r in c.execute(q).mappings().all()]

    def counts(self) -> dict[str, int]:
        with self.engine.connect() as c:
            return {
                t.name: c.execute(select(func.count()).select_from(t)).scalar_one()
                for t in (alerts, occupancy, camera_states, handovers)
            }
