"""``VideoSource`` on OpenCV's ``VideoCapture``: AVFoundation for Mac cameras, FFmpeg for streams, files."""

from __future__ import annotations

import sys
import time

import cv2

from video.sources.base import Frame, SourceKind, SourceSpec, VideoSource

OPEN_TIMEOUT_MS = 5000
READ_TIMEOUT_MS = 3000


class OpenCVSource(VideoSource):
    def __init__(self, spec: SourceSpec) -> None:
        super().__init__(spec)
        self._cap: cv2.VideoCapture | None = None
        self._frame_interval = 0.0
        self._last_read = 0.0

    def open(self) -> None:
        if self.spec.kind is SourceKind.WEBCAM:
            api = cv2.CAP_AVFOUNDATION if sys.platform == "darwin" else cv2.CAP_ANY
            cap = cv2.VideoCapture(int(self.spec.target), api)
        elif self.spec.kind is SourceKind.STREAM:
            # bounded waits, so an unplugged phone can never block the capture thread (or a stop) for long
            cap = cv2.VideoCapture(
                self.spec.target,
                cv2.CAP_FFMPEG,
                [
                    cv2.CAP_PROP_OPEN_TIMEOUT_MSEC,
                    OPEN_TIMEOUT_MS,
                    cv2.CAP_PROP_READ_TIMEOUT_MSEC,
                    READ_TIMEOUT_MS,
                ],
            )
        else:
            cap = cv2.VideoCapture(self.spec.target, cv2.CAP_FFMPEG)
        if not cap.isOpened():
            cap.release()
            raise OSError(self._open_error())
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # keep latency low on live sources
        if self.spec.kind is SourceKind.FILE:
            fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
            self._frame_interval = 1.0 / fps
        self._cap = cap

    def read(self) -> Frame | None:
        cap = self._cap
        if cap is None:
            return None
        if self.spec.kind is SourceKind.FILE:
            self._pace()
        ok, frame = cap.read()
        if not ok and self.spec.kind is SourceKind.FILE:
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)  # loop recorded video
            ok, frame = cap.read()
        return frame if ok else None  # type: ignore[return-value]

    def close(self) -> None:
        cap, self._cap = self._cap, None
        if cap is not None:
            cap.release()

    def _pace(self) -> None:
        wait = self._frame_interval - (time.monotonic() - self._last_read)
        if wait > 0:
            time.sleep(wait)
        self._last_read = time.monotonic()

    def _open_error(self) -> str:
        match self.spec.kind:
            case SourceKind.WEBCAM:
                hint = (
                    " On a Mac, allow camera access for the app that started the API "
                    "(System Settings > Privacy & Security > Camera)."
                    if sys.platform == "darwin"
                    else ""
                )
                return f"Could not open camera {self.spec.target}.{hint}"
            case SourceKind.STREAM:
                hint = (
                    " Phone apps use a self-signed certificate that cannot be verified: use the same address "
                    "with http:// instead."
                    if self.spec.target.lower().startswith("https://")
                    else ""
                )
                return (
                    f"Could not connect to {self.spec.display_target}. Check the phone's camera app is "
                    f"streaming and that the phone and this computer are on the same Wi-Fi.{hint}"
                )
            case SourceKind.FILE:
                return f"Could not read video file {self.spec.target}"
