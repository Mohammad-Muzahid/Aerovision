"""Where frames come from. One interface, ``VideoSource``, covers the Mac's built-in camera, a phone streaming
over Wi-Fi (MJPEG or RTSP) and a recorded video file, so the pipeline never needs to know which it has."""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import numpy as np
from numpy.typing import NDArray

Frame = NDArray[np.uint8]  # H x W x 3, BGR (OpenCV order)

STREAM_SCHEMES = frozenset({"http", "https", "rtsp", "rtsps"})
VIDEO_SUFFIXES = frozenset({".mp4", ".mov", ".avi", ".mkv", ".m4v"})


class SourceKind(StrEnum):
    WEBCAM = "webcam"  # a camera attached to this computer, by index (0 = the built-in camera)
    STREAM = "stream"  # a network camera, e.g. an Android phone running IP Webcam or DroidCam
    FILE = "file"  # a recorded video, played in a loop


class SourceError(ValueError):
    """The source description is invalid (bad URL, missing file, ...)."""


@dataclass(frozen=True)
class SourceSpec:
    kind: SourceKind
    target: str  # webcam index, stream URL or file path

    def validated(self) -> SourceSpec:
        target = self.target.strip()
        match self.kind:
            case SourceKind.WEBCAM:
                if not re.fullmatch(r"\d{1,2}", target):
                    raise SourceError("A computer camera is chosen by number: 0 is the built-in camera")
            case SourceKind.STREAM:
                parts = urlsplit(target)
                if parts.scheme.lower() not in STREAM_SCHEMES or not parts.hostname:
                    raise SourceError("A stream needs a full http://, https:// or rtsp:// address")
            case SourceKind.FILE:
                path = Path(target).expanduser()
                if path.suffix.lower() not in VIDEO_SUFFIXES:
                    raise SourceError(f"Video files must be one of {', '.join(sorted(VIDEO_SUFFIXES))}")
                if not path.is_file():
                    raise SourceError(f"No video file at {path}")
                target = str(path.resolve())
        return SourceSpec(self.kind, target)

    @property
    def display_target(self) -> str:
        """The target with any password in a stream URL removed, safe to show or log."""
        if self.kind is not SourceKind.STREAM:
            return self.target
        parts = urlsplit(self.target)
        if parts.username is None and parts.password is None:
            return self.target
        host = parts.hostname or ""
        if parts.port:
            host = f"{host}:{parts.port}"
        return urlunsplit((parts.scheme, f"***@{host}", parts.path, parts.query, parts.fragment))


class VideoSource(ABC):
    """Opens a source and returns frames. Implementations must be safe to ``close`` from another thread."""

    def __init__(self, spec: SourceSpec) -> None:
        self.spec = spec

    @abstractmethod
    def open(self) -> None:
        """Connects; raises ``OSError`` when the device or stream cannot be opened."""

    @abstractmethod
    def read(self) -> Frame | None:
        """The next frame, or ``None`` when the source has stopped delivering frames."""

    @abstractmethod
    def close(self) -> None: ...

    @property
    def is_live(self) -> bool:
        """Live sources drop frames when processing is slower; files are read at their own frame rate."""
        return self.spec.kind is not SourceKind.FILE
