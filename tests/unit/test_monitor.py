from dataclasses import dataclass

from backend.services.monitor import Monitor, Severity
from cv.analytics.zones import Zone, ZoneKind, ZoneLevel, ZoneStats
from video.pipelines.camera import CameraState


@dataclass
class Rec:
    id: str
    name: str


class Pipe:
    def __init__(self, state, error=None):
        self.state, self.error = state, error

    def stats(self):
        class S:
            pass

        s = S()
        s.state, s.last_error = self.state, self.error
        return s


class StubCameras:
    def __init__(self):
        self.cams = [(Rec("cam-1", "Phone 1"), Pipe(CameraState.RECONNECTING, "Could not connect"))]
        self.zone_list = []

    def list(self):
        return self.cams

    def zones(self):
        return self.zone_list


def test_a_camera_is_reported_offline_only_after_the_grace_period_and_clears_itself():
    cams = StubCameras()
    m = Monitor(cams, camera_offline_after=10)
    m.tick(now=100)
    m.tick(now=105)
    assert m.alerts()[0] == []
    m.tick(now=111)
    (alert,), _ = m.alerts()
    assert (alert.type, alert.severity, alert.title) == (
        "camera_offline",
        Severity.WARNING,
        "Phone 1 is offline",
    )
    assert alert.detail == "Could not connect"
    cams.cams = [(Rec("cam-1", "Phone 1"), Pipe(CameraState.LIVE))]
    m.tick(now=112)
    assert len(m.alerts()[0]) == 1  # back for a second: not cleared yet
    m.tick(now=118)
    active, recent = m.alerts()
    assert active == []
    assert recent[0].cleared_at is not None


def test_zone_over_capacity_alert_and_occupancy_samples():
    cams = StubCameras()
    cams.cams = []
    zone = Zone("z1", "cam-1", "Queue", ZoneKind.QUEUE, ((0, 0), (1, 0), (1, 1)), capacity=2)
    cams.zone_list = [(zone, ZoneStats(occupancy=3, level=ZoneLevel.OVER, over_since=50.0))]
    m = Monitor(cams, over_capacity_after=5, sample_every=5)
    m.tick(now=52)
    assert m.alerts()[0] == []
    m.tick(now=56)
    (alert,), _ = m.alerts()
    assert (alert.severity, alert.detail) == (Severity.CRITICAL, "3 people, capacity 2")
    assert [s.zones for s in m.occupancy()] == [{"z1": 3}]
    cams.zone_list = [(zone, None)]  # camera went down: no number, not zero
    m.tick(now=61)
    assert m.occupancy()[-1].zones == {"z1": None}


def test_a_count_hovering_at_the_limit_does_not_flap_the_alert():
    cams = StubCameras()
    cams.cams = []
    zone = Zone("z1", "cam-1", "Queue", ZoneKind.QUEUE, ((0, 0), (1, 0), (1, 1)), capacity=2)
    over = [(zone, ZoneStats(occupancy=3, level=ZoneLevel.OVER, over_since=0.0))]
    under = [(zone, ZoneStats(occupancy=2, level=ZoneLevel.BUSY))]
    m = Monitor(cams, over_capacity_after=5, clear_after=5)
    cams.zone_list = over
    m.tick(now=6)
    for t, state in [(7, under), (8, over), (9, under), (10, over), (11, under)]:
        cams.zone_list = (
            state
            if state is under
            else [(zone, ZoneStats(occupancy=3, level=ZoneLevel.OVER, over_since=t - 6.0))]
        )
        m.tick(now=t)
    active, recent = m.alerts()
    assert len(active) == 1
    assert recent == []  # never cleared while it kept coming back
