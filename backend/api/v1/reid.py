"""Cross-camera Re-ID: anonymous global identities, camera-to-camera handovers, and the model's state."""

import time
from datetime import UTC, datetime
from pathlib import Path

from fastapi import APIRouter, Depends, Request

from backend.config.settings import Settings, get_settings
from backend.schemas.reid import HandoverOut, IdentityOut, ReidOut, TransitionOut
from backend.services.cameras import CameraManager

router = APIRouter(tags=["reid"])


def _at(ts: float) -> datetime:
    return datetime.fromtimestamp(ts, UTC)


@router.get("/reid", response_model=ReidOut)
def reid(request: Request, settings: Settings = Depends(get_settings)) -> ReidOut:  # noqa: B008
    manager: CameraManager = request.app.state.cameras
    service = manager.reid
    if service is None:
        return ReidOut(
            enabled=False, state="off", error=None, device=None, model=None, threshold=None, ttl_seconds=None,
            crops_embedded=0, crops_dropped=0, embed_ms=None, active_people=0, identities_in_window=0,
            cross_camera=0, linked_tracks=0, handovers=[], identities=[],
        )  # fmt: skip
    status = service.status()
    snap = service.registry.snapshot(time.time())
    return ReidOut(
        enabled=True,
        state=status.state,
        error=status.error,
        device=status.device,
        model=Path(settings.reid_weights).stem,
        threshold=service.registry.threshold,
        threshold_low=service.registry.threshold_low,
        ttl_seconds=service.registry.ttl_seconds,
        crops_embedded=status.embedded,
        crops_dropped=status.dropped,
        embed_ms=round(status.embed_ms, 1) if status.embed_ms is not None else None,
        active_people=snap.active_people,
        identities_in_window=len(snap.identities),
        cross_camera=snap.cross_camera,
        linked_tracks=snap.linked_tracks,
        handovers=[HandoverOut(**h.__dict__) for h in snap.handovers],
        transitions=[TransitionOut(**e.__dict__) for e in service.registry.graph.edges()],
        pending_tracks=snap.pending_tracks,
        refused_unreachable=snap.refused_unreachable,
        identities=[
            IdentityOut(
                global_id=i.global_id,
                first_seen=_at(i.first_seen),
                last_seen=_at(i.last_seen),
                cameras=i.cameras,
                current_cameras=i.current_cameras,
                sightings=i.sightings,
                match_similarity=i.match_similarity,
            )
            for i in snap.identities
        ],
    )
