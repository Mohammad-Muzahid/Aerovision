"""Operations copilot (questions answered from live data and runbooks) and VLM scene reviews."""

from dataclasses import asdict
from typing import Any

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, Field

from ai.llm import LlmError
from backend.services.ai import AiService
from backend.services.cameras import CameraManager, CameraNotFoundError

router = APIRouter(prefix="/ai", tags=["ai"])


class Turn(BaseModel):
    role: str = Field(pattern="^(user|assistant)$")
    content: str = Field(max_length=4000)


class AskIn(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    history: list[Turn] = Field(default_factory=list, max_length=12)


class ReviewIn(BaseModel):
    decision: str = Field(pattern="^(confirmed|dismissed)$")


def _ai(request: Request) -> AiService:
    service: AiService | None = request.app.state.copilot
    if service is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "AI is switched off (AEROVISION_AI_ENABLED)")
    return service


def _ready(service: AiService) -> None:
    if service.state != "ready":
        service.refresh()
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, service.problem or "AI is still starting")


@router.get("/status")
def ai_status(request: Request) -> dict[str, Any]:
    service: AiService | None = request.app.state.copilot
    if service is None:
        return {"state": "off", "problem": "AI is switched off (AEROVISION_AI_ENABLED)"}
    service.refresh()
    return service.info()


@router.post("/ask")
def ask(body: AskIn, request: Request) -> dict[str, Any]:
    service = _ai(request)
    _ready(service)
    try:
        answer = service.copilot.ask(body.question, [t.model_dump() for t in body.history])
    except LlmError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from None
    return asdict(answer)


@router.post("/vlm/{camera_id}")
def describe(camera_id: str, request: Request) -> dict[str, Any]:
    service = _ai(request)
    _ready(service)
    manager: CameraManager = request.app.state.cameras
    try:
        record, pipeline = manager.get(camera_id)
    except CameraNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Camera not found") from None
    jpeg = pipeline.latest_jpeg()[1] if pipeline else None
    if jpeg is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "The camera has no image yet; switch it on first")
    try:
        obs = service.vlm.describe(camera_id, record.name, jpeg)
    except LlmError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from None
    return asdict(obs)


@router.get("/vlm")
def observations(request: Request) -> list[dict[str, Any]]:
    service: AiService | None = request.app.state.copilot
    return [asdict(o) for o in service.vlm.list()] if service else []


@router.post("/vlm/{obs_id}/review")
def review(obs_id: str, body: ReviewIn, request: Request) -> dict[str, Any]:
    service = _ai(request)
    try:
        return asdict(service.vlm.review(obs_id, body.decision))
    except KeyError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such observation") from None
