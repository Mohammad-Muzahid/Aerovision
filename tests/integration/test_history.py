"""Needs a local PostgreSQL with a database named aerovision_test (createdb aerovision_test)."""

import os
from datetime import UTC, datetime, timedelta

import pytest

URL = os.environ.get("AEROVISION_TEST_DATABASE_URL", "postgresql+psycopg://localhost/aerovision_test")

pytestmark = pytest.mark.integration


@pytest.fixture
def store():
    from backend.repositories.history import HistoryStore, metadata

    s = HistoryStore(URL)
    if s.check():
        pytest.skip(f"PostgreSQL not reachable at {URL}")
    metadata.drop_all(s.engine)
    s.start()
    yield s
    s.stop()


def test_events_are_written_and_read_back(store):
    from streaming.events import EventBus

    bus = EventBus()
    bus.subscribe(store.on_event)
    now = datetime.now(UTC).replace(microsecond=0)
    alert = {
        "id": "zone_over:z1", "type": "zone_over_capacity", "severity": "critical", "title": "Gate over",
        "detail": "12 people, capacity 10", "source_id": "z1", "raised_at": now.isoformat(),
    }  # fmt: skip
    bus.publish("alert", {"action": "raised", **alert, "cleared_at": None})
    bus.publish(
        "alert", {"action": "cleared", **alert, "cleared_at": (now + timedelta(seconds=30)).isoformat()}
    )
    for people in (3, 7, 5):
        bus.publish(
            "occupancy",
            {"zones": [
                {"zone_id": "z1", "name": "Gate", "camera_id": "c1", "capacity": 10, "people": people},
                {"zone_id": "z2", "name": "Queue", "camera_id": "c1", "capacity": None, "people": None},
            ]},
        )  # fmt: skip
    bus.publish("camera_state", {"camera_id": "c1", "name": "Cam", "state": "live", "detail": None})
    bus.publish("reid_handover", {"from_camera": "c1", "to_camera": "c2", "transit_seconds": 12.5})
    store.flush()

    assert store.counts() == {"alerts": 1, "zone_occupancy": 3, "camera_states": 1, "reid_handovers": 1}
    [row] = store.recent_alerts()
    assert row["cleared_at"] is not None
    since = now - timedelta(hours=1)
    series = store.occupancy_series(since, "hour")
    assert series[0]["zone_id"] == "z1"
    assert sum(s["samples"] for s in series) == 3
    assert max(s["peak"] for s in series) == 7
    assert max(h["peak"] for h in store.hour_of_day(since, "Asia/Dubai")) == 7
    assert store.alerts_per_day(since, "Asia/Dubai")[0]["count"] == 1
    [h] = store.handover_totals(since)
    assert (h["from_camera"], h["to_camera"], h["count"]) == ("c1", "c2", 1)


def test_api_reports_database_healthy_and_serves_history(settings, cameras, store):
    from fastapi.testclient import TestClient

    from backend.main import create_app

    settings = settings.model_copy(update={"database_url": URL})
    with TestClient(create_app(settings, cameras)) as c:
        status = {s["name"]: s for s in c.get("/api/v1/system/status").json()}
        assert status["Database"]["state"] == "healthy"
        body = c.get("/api/v1/analytics/history?days=1").json()
        assert body["available"] is True
        assert body["timezone"] == "Asia/Dubai"


def test_purge_deletes_rows_older_than_retention(store):
    from sqlalchemy import insert

    from backend.repositories.history import occupancy

    old = datetime.now(UTC) - timedelta(days=40)
    with store.engine.begin() as c:
        c.execute(insert(occupancy).values(zone_id="z", zone_name="Z", camera_id="c", at=old, people=1))
        c.execute(
            insert(occupancy).values(
                zone_id="z", zone_name="Z", camera_id="c", at=datetime.now(UTC), people=2
            )
        )
    store.retention_days = lambda: 30
    assert store.purge() == 1
    assert store.counts()["zone_occupancy"] == 1
