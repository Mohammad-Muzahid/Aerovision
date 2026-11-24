"""Incident queue and lifecycle."""

from dataclasses import asdict
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request, status
from pydantic import BaseModel, Field

from backend.services.incidents import IncidentError, IncidentStore, Severity, Status

router = APIRouter(prefix="/incidents", tags=["incidents"])


class IncidentIn(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    severity: Severity = Severity.MEDIUM
    note: str = Field(default="", max_length=2000)
    camera_id: str = ""
    zone_id: str = ""


class TransitionIn(BaseModel):
    status: Status
    note: str = Field(default="", max_length=2000)
    root_cause: str = Field(default="", max_length=2000)


class AssignIn(BaseModel):
    owner: str = Field(min_length=1, max_length=80)


class NoteIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


def _store(request: Request) -> IncidentStore:
    store: IncidentStore = request.app.state.incidents
    return store


def _actor(request: Request) -> str:
    session = getattr(request.state, "session", None)
    return session.username if session else "local"


@router.get("")
def list_incidents(request: Request, state: Status | None = Query(None, alias="status")) -> dict[str, Any]:  # noqa: B008
    store = _store(request)
    return {
        "counts": store.counts(),
        "incidents": [asdict(i) for i in store.list(state.value if state else None)],
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create(body: IncidentIn, request: Request) -> dict[str, Any]:
    evidence = {k: v for k, v in (("camera", body.camera_id), ("zone", body.zone_id)) if v}
    try:
        inc = _store(request).create(
            body.title, body.severity, _actor(request), evidence=evidence, note=body.note
        )
    except IncidentError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from None
    return asdict(inc)


@router.post("/from-vlm/{obs_id}", status_code=status.HTTP_201_CREATED)
def from_vlm(obs_id: str, request: Request) -> dict[str, Any]:
    """Opens an incident from a VLM observation an operator has confirmed."""
    service = request.app.state.copilot
    obs = next((o for o in (service.vlm.list() if service else []) if o.id == obs_id), None)
    if obs is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such observation")
    if obs.review != "confirmed":
        raise HTTPException(status.HTTP_409_CONFLICT, "Confirm the observation first")
    concerns = [f.what for f in obs.findings if f.concern] or [obs.summary]
    inc = _store(request).create(
        f"{obs.camera_name}: {concerns[0]}"[:200], Severity.MEDIUM, _actor(request), "vlm", obs.id,
        {"camera": obs.camera_id}, f"Confirmed VLM finding ({obs.model}): {obs.summary}",
    )  # fmt: skip
    return asdict(inc)


def _change(request: Request, fn: Any, *args: Any) -> dict[str, Any]:
    try:
        return asdict(fn(*args))
    except KeyError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such incident") from None
    except IncidentError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from None


@router.post("/{incident_id}/status")
def transition(incident_id: str, body: TransitionIn, request: Request) -> dict[str, Any]:
    store = _store(request)
    return _change(
        request, store.transition, incident_id, body.status, _actor(request), body.note, body.root_cause
    )


@router.post("/{incident_id}/assign")
def assign(incident_id: str, body: AssignIn, request: Request) -> dict[str, Any]:
    return _change(request, _store(request).assign, incident_id, body.owner, _actor(request))


@router.post("/{incident_id}/notes")
def note(incident_id: str, body: NoteIn, request: Request) -> dict[str, Any]:
    return _change(request, _store(request).note, incident_id, body.text, _actor(request))
