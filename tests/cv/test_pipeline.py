"""The camera pipeline end to end with a synthetic source and a scripted detector (needs OpenCV)."""

import time
from typing import ClassVar

import pytest

cv2 = pytest.importorskip("cv2")
np = pytest.importorskip("numpy")

from tests.fakes import FakeDetector, FakeSource  # noqa: E402
from video.pipelines.camera import CameraPipeline, CameraState  # noqa: E402
from video.sources.base import SourceKind, SourceSpec  # noqa: E402

SPEC = SourceSpec(SourceKind.STREAM, "http://192.168.1.20:8080/video")


def wait_for(condition, timeout=5.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.02)
    return False


def test_frames_are_detected_tracked_drawn_and_encoded():
    pipeline = CameraPipeline("cam-test", SPEC, FakeSource, FakeDetector)
    pipeline.start()
    try:
        assert wait_for(lambda: pipeline.stats().frames_processed >= 5)
        stats = pipeline.stats()
        assert stats.state is CameraState.LIVE
        assert stats.device == "cpu"
        assert stats.resolution == (320, 240)
        assert stats.counts == {"person": 1, "suitcase": 1}
        assert {t.track_id for t in stats.active_tracks} == {7, 8}
        assert stats.unique_track_ids == 2
        assert stats.stage_ms["inference"] == 2.0  # passes the detector's measurement through unchanged
        assert stats.stage_ms["draw"] is not None
        assert stats.stage_ms["encode"] is not None
        seq, jpeg = pipeline.latest_jpeg()
        assert seq >= 5
        image = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR)
        assert image.shape == (240, 320, 3)
    finally:
        pipeline.stop()
    assert pipeline.stats().state is CameraState.STOPPED


def test_an_unreachable_source_reports_the_reason_and_keeps_retrying(monkeypatch):
    monkeypatch.setattr(FakeSource, "fail_open", True)
    pipeline = CameraPipeline("cam-test", SPEC, FakeSource, FakeDetector, max_backoff_seconds=0.05)
    pipeline.start()
    try:
        assert wait_for(lambda: pipeline.stats().state is CameraState.RECONNECTING)
        assert "Could not connect" in (pipeline.stats().last_error or "")
        assert pipeline.latest_jpeg() == (0, None)
        monkeypatch.setattr(FakeSource, "fail_open", False)  # the phone comes back
        assert wait_for(lambda: pipeline.stats().state is CameraState.LIVE)
        assert pipeline.stats().last_error is None
    finally:
        pipeline.stop()


def test_large_frames_are_scaled_down_before_detection():
    class BigSource(FakeSource):
        def read(self):
            time.sleep(0.01)
            return np.zeros((1080, 1920, 3), np.uint8) if self.opened else None

    pipeline = CameraPipeline("cam-test", SPEC, BigSource, FakeDetector, max_width=960)
    pipeline.start()
    try:
        assert wait_for(lambda: pipeline.stats().resolution is not None)
        assert pipeline.stats().resolution == (960, 540)
    finally:
        pipeline.stop()


def test_stopping_never_closes_the_camera_from_another_thread_and_can_return_at_once():
    from tests.fakes import SlowSource

    SlowSource.closed_on, SlowSource.read_threads = [], set()
    pipeline = CameraPipeline("cam-slow", SPEC, SlowSource, FakeDetector)
    pipeline.start()
    time.sleep(0.2)  # the capture thread is now inside a 1 s read()
    start = time.monotonic()
    pipeline.stop(wait=False)
    assert time.monotonic() - start < 0.1  # the caller (an API request) is not blocked
    assert pipeline.stats().state is CameraState.STOPPED
    assert pipeline.join(timeout=3.0)  # the threads finish once the read returns
    assert SlowSource.closed_on == ["capture-cam-slow"]  # released by the thread that reads it
    assert SlowSource.read_threads == {"capture-cam-slow"}


def test_a_restarted_camera_reports_fresh_numbers():
    pipeline = CameraPipeline("cam-test", SPEC, FakeSource, FakeDetector)
    pipeline.start()
    assert wait_for(lambda: pipeline.stats().frames_processed >= 10)
    pipeline.stop()
    pipeline.start()
    try:
        first = pipeline.stats()
        assert first.frames_processed < 10
        assert first.state in {CameraState.STARTING, CameraState.LIVE}
        assert pipeline.latest_jpeg()[1] is None or first.frames_processed > 0
        assert wait_for(lambda: pipeline.stats().state is CameraState.LIVE)
    finally:
        pipeline.stop()


class HalfSource(FakeSource):
    """Left half black, right half white: shows which way the image is flipped."""

    def read(self):
        frame = super().read()
        if frame is not None:
            frame[:, :160], frame[:, 160:] = 0, 255
        return frame


class SeeingDetector(FakeDetector):
    seen: ClassVar[list[int]] = []

    def detect(self, frame):
        SeeingDetector.seen.append(int(frame[:, :160].mean()))
        return super().detect(frame)


def test_mirror_flips_frames_before_detection_and_restarts_tracking():
    mirror = {"on": False}
    SeeingDetector.seen = []
    pipeline = CameraPipeline("cam-test", SPEC, HalfSource, SeeingDetector, mirror=lambda: mirror["on"])
    pipeline.start()
    try:
        deadline = time.monotonic() + 5
        while not SeeingDetector.seen and time.monotonic() < deadline:
            time.sleep(0.01)
        assert SeeingDetector.seen[-1] == 0  # as sent: left half dark
        mirror["on"] = True
        pipeline.reset_tracks()
        deadline = time.monotonic() + 5
        while SeeingDetector.seen[-1] != 255 and time.monotonic() < deadline:
            time.sleep(0.01)
        assert SeeingDetector.seen[-1] == 255  # flipped: the detector sees the bright half on the left
    finally:
        pipeline.stop()
