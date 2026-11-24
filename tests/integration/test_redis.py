"""Needs a Redis server; set AEROVISION_TEST_REDIS_URL (default redis://localhost:6390/15)."""

import json
import os

import pytest

URL = os.environ.get("AEROVISION_TEST_REDIS_URL", "redis://localhost:6390/15")
pytestmark = pytest.mark.integration


def test_events_land_in_redis_streams():
    import redis

    from streaming.events import EventBus, RedisTransport

    client = redis.Redis.from_url(URL)
    try:
        client.ping()
    except redis.exceptions.ConnectionError:
        pytest.skip(f"Redis not reachable at {URL}")
    client.delete("aerovision:alert")
    bus = EventBus([RedisTransport(URL)])
    bus.publish("alert", {"action": "raised", "id": "camera_offline:c1"})
    [(_, fields)] = client.xrange("aerovision:alert")
    assert json.loads(fields[b"json"])["id"] == "camera_offline:c1"
    t, stats = bus.transport("redis")
    assert t.check() is None and stats.sent == 1
    client.delete("aerovision:alert")
