"""Test doubles for the camera pipeline: a synthetic frame source and a scripted detector."""

from __future__ import annotations

import time
from typing import ClassVar

import numpy as np

from cv.detection.types import Detection, StageTimes
from video.sources.base import Frame, SourceSpec, VideoSource


class FakeSource(VideoSource):
    """Delivers grey 320x240 frames at about 100 per second. ``fail_open`` simulates an unreachable phone."""

    fail_open = False

    def __init__(self, spec: SourceSpec) -> None:
        super().__init__(spec)
        self.opened = False

    def open(self) -> None:
        if self.fail_open:
            raise OSError("Could not connect to the test stream")
        self.opened = True

    def read(self) -> Frame | None:
        if not self.opened:
            return None
        time.sleep(0.01)
        return np.full((240, 320, 3), 90, dtype=np.uint8)

    def close(self) -> None:
        self.opened = False


class FakeDetector:
    """Always sees one person (track 7) and one suitcase (track 8) moving right one pixel per frame."""

    def __init__(self) -> None:
        self.frames = 0
        self.resets = 0

    @property
    def device(self) -> str:
        return "cpu"

    def detect(self, frame: Frame) -> tuple[list[Detection], StageTimes]:
        self.frames += 1
        x = float(self.frames % 200)
        return (
            [
                Detection(0, "person", 0.9, (x, 20.0, x + 40, 200.0), track_id=7),
                Detection(28, "suitcase", 0.6, (x + 50, 150.0, x + 90, 200.0), track_id=8),
            ],
            StageTimes(preprocess=1.0, inference=2.0, postprocess=0.5, extras={"tracking": 0.1}),
        )

    def reset(self) -> None:
        self.resets += 1


class SlowSource(FakeSource):
    """A camera whose read() takes ``delay`` seconds, like a stalled phone. Records which thread closes it."""

    delay = 1.0
    closed_on: ClassVar[list[str]] = []
    read_threads: ClassVar[set[str]] = set()

    def read(self) -> Frame | None:
        import threading

        SlowSource.read_threads.add(threading.current_thread().name)
        time.sleep(self.delay)
        return super().read()

    def close(self) -> None:
        import threading

        SlowSource.closed_on.append(threading.current_thread().name)
        super().close()
