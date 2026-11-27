"""Edge → site uplink: forwards this node's events to the site, surviving network outages.

An edge node runs cameras, detection, tracking, zones and alerts next to the cameras; only small anonymised
events leave it (never video). Every event published on the local bus for a forwarded topic is written to a
SQLite outbox on disk first, then a sender thread posts batches, oldest first, to the site's
``/api/v1/edge/ingest``. The site answers with the last sequence number it has stored; only those rows are
deleted. So:

- a network outage or a site restart loses nothing: the backlog is replayed in order when the link returns;
- a batch that reached the site but whose answer was lost is sent again and skipped by the site (it keeps
  the last sequence per node), so nothing is counted twice;
- the outbox is bounded (``max_rows``): when it is full the oldest events are dropped and counted.

Authentication: a per-node token (``Authorization: Bearer``), and, when certificates are configured, mutual
TLS: the node presents a client certificate issued by the site's private CA and checks the site's
certificate against the same CA (``scripts/mtls.sh``).
"""

from __future__ import annotations

import json
import logging
import sqlite3
import ssl
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import httpx

from streaming.events import Event

log = logging.getLogger("aerovision.uplink")

FORWARDED = frozenset(
    {"alert", "occupancy", "camera_state", "reid_handover"}
)  # the site opens its own incidents
BATCH = 200
BACKOFF = (1.0, 2.0, 5.0, 10.0, 30.0, 60.0)


@dataclass(frozen=True)
class UplinkStatus:
    site_url: str
    node_id: str
    connected: bool
    mtls: bool
    backlog: int  # events waiting in the outbox
    sent: int
    dropped: int  # oldest events discarded because the outbox was full
    last_success: float | None  # unix time
    last_error: str | None


def tls_context(ca_file: str = "", client_cert: str = "", client_key: str = "") -> ssl.SSLContext:
    """Verifies the site against ``ca_file`` (or the system store) and presents the client certificate.

    Built here rather than through httpx's ``verify=<path>`` and ``cert=`` arguments: with a CA path,
    httpx 0.28 does not send the client certificate, and the site's mTLS listener drops the connection.
    """
    ctx = ssl.create_default_context(cafile=ca_file or None)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    if client_cert:
        ctx.load_cert_chain(client_cert, client_key or None)
    return ctx


class Uplink:
    def __init__(
        self,
        site_url: str,
        node_id: str,
        token: str,
        outbox: Path,
        *,
        max_rows: int = 100_000,
        ca_file: str = "",
        client_cert: str = "",
        client_key: str = "",
        timeout: float = 10.0,
        client: httpx.Client | None = None,
    ) -> None:
        self.site_url = site_url.rstrip("/")
        self.node_id = node_id
        self._token = token
        self._max_rows = max_rows
        self._mtls = bool(client_cert)
        outbox.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(outbox), check_same_thread=False, isolation_level=None)
        self._db.execute("pragma journal_mode=wal")
        self._db.execute(
            "create table if not exists outbox (seq integer primary key autoincrement, body text)"
        )
        self._lock = threading.Lock()
        self._client = client or httpx.Client(
            timeout=timeout, verify=tls_context(ca_file, client_cert, client_key)
        )
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._sent = self._dropped = 0
        self._connected = False
        self._last_success: float | None = None
        self._last_error: str | None = None

    # ── input: an event bus subscriber ───────────────────────────────────────────────────────────────
    def on_event(self, event: Event) -> None:
        if event.get("topic") not in FORWARDED or event.get("node"):
            return  # not forwarded, or already from another node
        with self._lock:
            self._db.execute("insert into outbox (body) values (?)", (json.dumps(event),))
            over = self._count() - self._max_rows
            if over > 0:
                self._db.execute(
                    "delete from outbox where seq in (select seq from outbox order by seq limit ?)", (over,)
                )
                self._dropped += over
        self._wake.set()

    # ── lifecycle ────────────────────────────────────────────────────────────────────────────────────
    def start(self) -> None:
        if self._thread is None:
            self._stop.clear()
            self._thread = threading.Thread(target=self._run, name="uplink", daemon=True)
            self._thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        self._stop.set()
        self._wake.set()
        if self._thread is not None:
            self._thread.join(timeout)
            self._thread = None
        self._client.close()

    def status(self) -> UplinkStatus:
        with self._lock:
            backlog = self._count()
        return UplinkStatus(
            self.site_url, self.node_id, self._connected, self._mtls, backlog, self._sent, self._dropped,
            self._last_success, self._last_error,
        )  # fmt: skip

    # ── sending ──────────────────────────────────────────────────────────────────────────────────────
    def flush_once(self) -> int:
        """Sends one batch. Returns how many events the site confirmed (0 when the outbox is empty)."""
        with self._lock:
            rows = self._db.execute("select seq, body from outbox order by seq limit ?", (BATCH,)).fetchall()
        if not rows:
            return 0
        payload = {"node": self.node_id, "events": [{"seq": s, "event": json.loads(b)} for s, b in rows]}
        response = self._client.post(
            f"{self.site_url}/api/v1/edge/ingest",
            json=payload,
            headers={"Authorization": f"Bearer {self._token}"},
        )
        response.raise_for_status()
        through = int(response.json()["accepted_through"])
        with self._lock:
            cur = self._db.execute("delete from outbox where seq <= ?", (through,))
        done = max(cur.rowcount, 0)
        self._sent += done
        return done

    def _run(self) -> None:
        failures = 0
        while not self._stop.is_set():
            try:
                done = self.flush_once()
                self._connected, self._last_error = True, None
                if done:
                    self._last_success = time.time()
                    failures = 0
                    continue  # more may be waiting
                self._wake.wait(1.0)
                self._wake.clear()
            except Exception as exc:
                self._connected = False
                self._last_error = f"{type(exc).__name__}: {str(exc)[:160]}"
                delay = BACKOFF[min(failures, len(BACKOFF) - 1)]
                if failures == 0:
                    log.warning("uplink to site failed", extra={"error": self._last_error})
                failures += 1
                self._stop.wait(delay)

    def _count(self) -> int:
        return int(self._db.execute("select count(*) from outbox").fetchone()[0])
