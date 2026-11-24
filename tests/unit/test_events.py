import pytest

from streaming.events import EventBus


class FakeTransport:
    name = "fake"

    def __init__(self, fail=False):
        self.sent, self.fail = [], fail

    def send(self, topic, event):
        if self.fail:
            raise ConnectionError("down")
        self.sent.append((topic, event))

    def check(self):
        return "down" if self.fail else None

    def close(self):
        pass


def test_publish_reaches_handlers_transports_and_recent():
    t = FakeTransport()
    bus = EventBus([t])
    got = []
    bus.subscribe(got.append)
    e = bus.publish("alert", {"action": "raised", "id": "x"})
    assert e["schema"] == 1 and e["topic"] == "alert" and e["at"]
    assert got == [e]
    assert t.sent == [("alert", e)]
    assert bus.recent("alert") == [e]
    assert bus.recent("occupancy") == []


def test_a_failing_transport_or_handler_does_not_stop_delivery():
    bad, good = FakeTransport(fail=True), FakeTransport()
    bad.name = "bad"
    bus = EventBus([bad, good])
    bus.subscribe(lambda e: 1 / 0)
    bus.publish("occupancy", {"zones": []})
    assert len(good.sent) == 1
    _, stats = bus.transport("bad")
    assert stats.failed == 1 and "down" in stats.last_error


def test_unknown_topic_is_rejected():
    with pytest.raises(ValueError, match="unknown topic"):
        EventBus().publish("nope", {})
