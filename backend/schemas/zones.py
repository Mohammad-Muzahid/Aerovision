"""API models for zones, alerts and occupancy history."""

from pydantic import BaseModel, Field

from backend.services.monitor import Severity
from cv.analytics.zones import ZoneKind, ZoneLevel


class ZoneIn(BaseModel):
    camera_id: str
    name: str = Field(min_length=1, max_length=40, examples=["Check-in queue"])
    kind: ZoneKind = ZoneKind.GENERAL
    points: list[tuple[float, float]] = Field(
        min_length=3, max_length=32, description="Polygon corners, normalised 0 to 1 of the image"
    )
    capacity: int | None = Field(default=None, ge=1, le=10_000, description="People; empty = no threshold")


class ZoneStatsOut(BaseModel):
    occupancy: int
    peak: int
    entries: int
    exits: int
    level: ZoneLevel
    longest_dwell_seconds: float | None = Field(description="Longest time a person now inside has been there")
    mean_dwell_seconds: float | None = Field(description="Average time spent inside, last 30 minutes")
    completed_visits: int


class ZoneOut(BaseModel):
    id: str
    camera_id: str
    name: str
    kind: ZoneKind
    points: list[tuple[float, float]]
    capacity: int | None
    stats: ZoneStatsOut | None = Field(description="Empty while the zone's camera is not live")


class AlertOut(BaseModel):
    id: str
    type: str
    severity: Severity
    title: str
    detail: str
    source_id: str
    raised_at: str
    cleared_at: str | None


class AlertsOut(BaseModel):
    active: list[AlertOut]
    recent: list[AlertOut] = Field(description="Cleared alerts, newest first")


class OccupancyOut(BaseModel):
    sample_seconds: float
    zones: list[ZoneOut]
    samples: list[dict[str, object]] = Field(
        description="[{at, <zone id>: people or null}, ...] oldest first"
    )
