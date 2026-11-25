"""API models for cameras and their live pipeline statistics."""

from pydantic import BaseModel, Field

from video.pipelines.camera import CameraState
from video.sources.base import SourceKind


class CameraCreate(BaseModel):
    name: str = Field(min_length=1, max_length=40, examples=["Check-in hall"])
    kind: SourceKind
    target: str = Field(
        min_length=1,
        max_length=500,
        description="0 for the built-in camera, a stream URL such as http://192.168.1.20:8080/video, "
        "or a path to a video file",
    )


class TrackOut(BaseModel):
    track_id: int
    label: str
    confidence: float
    age_seconds: float
    global_id: str | None = None


class CameraStatsOut(BaseModel):
    state: CameraState
    last_error: str | None
    device: str | None
    resolution: tuple[int, int] | None
    capture_fps: float | None
    processed_fps: float | None
    dropped_frames: int
    stage_ms: dict[str, float | None] = Field(description="Rolling mean over the last 60 frames, measured")
    counts: dict[str, int] = Field(description="Objects in the current frame, by class")
    active_tracks: list[TrackOut]
    unique_track_ids: int
    frames_processed: int
    last_frame_at: float | None = Field(
        description="Capture time of the newest processed frame, Unix seconds"
    )
    uptime_seconds: float | None


class CameraOut(BaseModel):
    id: str
    name: str
    kind: SourceKind
    target: str = Field(description="Passwords in stream URLs are masked")
    enabled: bool
    mirror: bool = Field(False, description="Image flipped left-right as it arrives")
    created_at: str
    stats: CameraStatsOut | None = Field(description="Empty while the camera is switched off")
