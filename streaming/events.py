"""Platform events: one publish call, delivered to every configured transport.

Topics (``TOPICS``) carry small JSON objects: alerts raised and cleared, zone occupancy samples, camera state
changes and Re-ID handovers. Transports:

- **in-process** (always on): subscribers in this API process, e.g. the PostgreSQL writer;
- **Redis Streams** when ``AEROVISION_REDIS_URL`` is set: ``XADD aerovision:<topic>`` (capped length);
- **Kafka** when ``AEROVISION_KAFKA_BOOTSTRAP_SERVERS`` is set: topic ``aerovision.<topic>``.

A transport that fails never blocks the pipeline: the error is counted and logged once a minute, and the
in-process delivery still happens. Every event carries ``schema`` (version), ``topic`` and ``at`` (UTC ISO).
"""

from __future__ import annotations

import json
import logging
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Protocol

log = logging.getLogger("aerovision.events")

SCHEMA_VERSION = 1
TOPICS = ("alert", "occupancy", "camera_state", "reid_handover", "incident")
Event = dict[str, Any]
Handler = Callable[[Event], None]


class Transport(Protocol):
    name: str

    def send(self, topic: str, event: Event) -> None: ...

    def check(self) -> str | None:
        """None when reachable, else a short reason."""

    def close(self) -> None: ...


@dataclass
class TransportStats:
    sent: int = 0
    failed: int = 0
    last_error: str | None = None
    last_logged: float = field(default=0.0)


class RedisTransport:
    name = "redis"

    def __init__(self, url: str, maxlen: int = 10_000) -> None:
        import redis  # noqa: PLC0415

        self._client = redis.Redis.from_url(url, socket_timeout=1.0, socket_connect_timeout=1.0)
        self._maxlen = maxlen

    def send(self, topic: str, event: Event) -> None:
        self._client.xadd(
            f"aerovision:{topic}", {"json": json.dumps(event)}, maxlen=self._maxlen, approximate=True
        )

    def check(self) -> str | None:
        try:
            self._client.ping()
        except Exception as exc:
            return f"{type(exc).__name__}: {exc}"
        return None

    def close(self) -> None:
        self._client.close()


class KafkaTransport:
    name = "kafka"

    def __init__(self, servers: str) -> None:
        from confluent_kafka import Producer  # type: ignore[import-not-found,unused-ignore]  # noqa: PLC0415

        self._servers = servers
        self._producer = Producer(
            {"bootstrap.servers": servers, "message.timeout.ms": 5000, "socket.timeout.ms": 2000}
        )

    def send(self, topic: str, event: Event) -> None:
        self._producer.produce(f"aerovision.{topic}", json.dumps(event).encode())
        self._producer.poll(0)

    def check(self) -> str | None:
        try:
            self._producer.list_topics(timeout=2.0)
        except Exception as exc:
            return f"{type(exc).__name__}: {exc}"
        return None

    def close(self) -> None:
        self._producer.flush(2.0)


class EventBus:
    def __init__(self, transports: list[Transport] | None = None, keep: int = 500) -> None:
        self._transports = transports or []
        self._stats = {t.name: TransportStats() for t in self._transports}
        self._handlers: list[Handler] = []
        self._recent: deque[Event] = deque(maxlen=keep)
        self._lock = threading.Lock()

    @classmethod
    def from_settings(cls, redis_url: str, kafka_servers: str) -> EventBus:
        transports: list[Transport] = []
        if redis_url:
            transports.append(RedisTransport(redis_url))
        if kafka_servers:
            try:
                transports.append(KafkaTransport(kafka_servers))
            except ImportError:
                log.error("Kafka is configured but confluent-kafka is not installed (uv sync --extra kafka)")
        return cls(transports)

    def subscribe(self, handler: Handler) -> None:
        self._handlers.append(handler)

    def publish(self, topic: str, payload: dict[str, Any]) -> Event:
        if topic not in TOPICS:
            raise ValueError(f"unknown topic {topic}")
        event: Event = {
            "schema": SCHEMA_VERSION,
            "topic": topic,
            "at": datetime.now(UTC).isoformat(),
            **payload,
        }
        with self._lock:
            self._recent.append(event)
        for handler in self._handlers:
            try:
                handler(event)
            except Exception:
                log.exception("event handler failed", extra={"topic": topic})
        self._send(topic, event)
        return event

    def _send(self, topic: str, event: Event) -> None:
        for t in self._transports:
            stats = self._stats[t.name]
            try:
                t.send(topic, event)
                stats.sent += 1
            except Exception as exc:
                stats.failed += 1
                stats.last_error = f"{type(exc).__name__}: {exc}"[:200]
                if time.monotonic() - stats.last_logged > 60:  # noqa: PLR2004
                    stats.last_logged = time.monotonic()
                    log.warning(
                        "event transport failed", extra={"transport": t.name, "error": stats.last_error}
                    )

    def ingest(self, event: Event) -> None:
        """Delivers an event that was published elsewhere (an edge node) as it is: its time is kept."""
        if event.get("topic") not in TOPICS:
            raise ValueError(f"unknown topic {event.get('topic')}")
        with self._lock:
            self._recent.append(event)
        for handler in self._handlers:
            try:
                handler(event)
            except Exception:
                log.exception("event handler failed", extra={"topic": event["topic"]})
        self._send(event["topic"], event)

    def recent(self, topic: str | None = None, limit: int = 100) -> list[Event]:
        with self._lock:
            items = [e for e in self._recent if topic is None or e["topic"] == topic]
        return items[-limit:][::-1]

    def transport(self, name: str) -> tuple[Transport, TransportStats] | None:
        for t in self._transports:
            if t.name == name:
                return t, self._stats[t.name]
        return None

    def close(self) -> None:
        for t in self._transports:
            try:
                t.close()
            except Exception:
                log.exception("closing transport failed", extra={"transport": t.name})
