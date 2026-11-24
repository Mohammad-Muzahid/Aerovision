from datetime import datetime

from pydantic import BaseModel


class IdentityOut(BaseModel):
    global_id: str
    first_seen: datetime
    last_seen: datetime
    cameras: list[str]  # camera IDs in the order visited
    current_cameras: list[str]
    sightings: int
    match_similarity: float | None


class HandoverOut(BaseModel):
    from_camera: str
    to_camera: str
    count: int
    mean_transit_seconds: float | None


class ReidOut(BaseModel):
    enabled: bool
    state: str  # off, loading, running, failed
    error: str | None
    device: str | None
    model: str | None
    threshold: float | None
    ttl_seconds: float | None
    crops_embedded: int
    crops_dropped: int
    embed_ms: float | None
    active_people: int
    identities_in_window: int
    cross_camera: int
    linked_tracks: int
    handovers: list[HandoverOut]
    identities: list[IdentityOut]
