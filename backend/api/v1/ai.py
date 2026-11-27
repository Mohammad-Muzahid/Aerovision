"""Operations assistant (questions answered from live data and runbooks) and VLM scene reviews."""

from dataclasses import asdict
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field

from ai.brains import BRAINS, Brain, BrainError, SignIn, sign_out
from ai.brains import describe as describe_brain
from ai.llm import LlmError
from backend.api.v1.auth import _require_admin
from backend.config.settings import Settings, get_settings
from backend.services.ai import AiService
from backend.services.cameras import CameraManager, CameraNotFoundError
from backend.services.conversations import ConversationNotFoundError, ConversationStore

router = APIRouter(prefix="/ai", tags=["ai"])


class Turn(BaseModel):
    role: str = Field(pattern="^(user|assistant)$")
    content: str = Field(max_length=4000)


class AskIn(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    history: list[Turn] = Field(default_factory=list, max_length=20)  # used only without a saved conversation
    conversation_id: str | None = Field(default=None, pattern="^[0-9a-f]{16}$")
    save: bool = True  # False: answer without saving (the old, stateless behaviour)


class RenameIn(BaseModel):
    title: str = Field(min_length=1, max_length=80)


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
def ai_status(request: Request, settings: Settings = Depends(get_settings)) -> dict[str, Any]:  # noqa: B008
    service: AiService | None = request.app.state.copilot
    if service is None:
        return {"state": "off", "problem": "AI is switched off (AEROVISION_AI_ENABLED)"}
    service.refresh()
    info = service.info()
    if (
        settings.ai_brain != "ollama"
    ):  # the assistant answers through a subscription tool; Ollama keeps VLM and runbooks
        brain = BRAINS[settings.ai_brain]
        info |= {
            "provider": f"{brain.label} (your {brain.by} subscription)",
            "chat_model": brain.label,
            "brain": brain.id,
            "local_state": info["state"],
            "state": "ready",
            "problem": None,
        }
    else:
        info["brain"] = "ollama"
    return info


def _store(request: Request) -> ConversationStore:
    store: ConversationStore | None = getattr(request.app.state, "conversations", None)
    if store is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Conversation history is not available")
    return store


def _owner(request: Request) -> str:
    session = getattr(request.state, "session", None)
    return session.username if session is not None else "local"


def _not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found")


@router.get("/conversations")
def conversations(request: Request) -> list[dict[str, Any]]:
    return [asdict(c) for c in _store(request).summaries(_owner(request))]


@router.get("/conversations/{conversation_id}")
def conversation(conversation_id: str, request: Request) -> dict[str, Any]:
    store, owner = _store(request), _owner(request)
    try:
        msgs = store.messages(owner, conversation_id)
    except ConversationNotFoundError:
        raise _not_found() from None
    return {"id": conversation_id, "messages": [asdict(m) for m in msgs]}


@router.patch("/conversations/{conversation_id}")
def rename_conversation(conversation_id: str, body: RenameIn, request: Request) -> dict[str, str]:
    try:
        _store(request).rename(_owner(request), conversation_id, body.title)
    except ConversationNotFoundError:
        raise _not_found() from None
    return {"status": "renamed"}


@router.delete("/conversations/{conversation_id}")
def delete_conversation(conversation_id: str, request: Request) -> dict[str, str]:
    try:
        _store(request).delete(_owner(request), conversation_id)
    except ConversationNotFoundError:
        raise _not_found() from None
    return {"status": "deleted"}


@router.post("/ask")
def ask(body: AskIn, request: Request, settings: Settings = Depends(get_settings)) -> dict[str, Any]:  # noqa: B008
    service = _ai(request)
    store: ConversationStore | None = getattr(request.app.state, "conversations", None) if body.save else None
    owner = _owner(request)
    cid = body.conversation_id
    if store is not None and cid is not None:
        try:
            history = store.memory(owner, cid)  # the saved chat is the assistant's memory
        except ConversationNotFoundError:
            raise _not_found() from None
    else:
        history = [t.model_dump() for t in body.history]
    try:
        if settings.ai_brain != "ollama":  # a subscription brain does not need the local model to be up
            answer = service.copilot.ask_subscription(settings.ai_brain, body.question, history)
        else:
            _ready(service)
            answer = service.copilot.ask(body.question, history)
    except LlmError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from None
    out = asdict(answer)
    if store is not None:
        if cid is None:
            cid = store.start(owner, body.question)
        store.add(owner, cid, "user", body.question)
        store.add(owner, cid, "assistant", answer.answer, {k: v for k, v in out.items() if k != "answer"})
        out["conversation_id"] = cid
    return out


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


# ── AI brain: which model answers, and signing a subscription tool in (admin only) ──────────────────────
SIGN_IN = SignIn()


class CodeIn(BaseModel):
    code: str = Field(min_length=4, max_length=600)


def _brain(brain_id: str) -> Brain:
    if brain_id not in BRAINS:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown brain")
    return BRAINS[brain_id]


@router.get("/brains")
def brains(settings: Settings = Depends(get_settings)) -> dict[str, Any]:  # noqa: B008
    listed = [describe_brain(b, settings.ai_brain) for b in BRAINS.values()]
    return {"active": settings.ai_brain, "brains": listed, "sign_in": SIGN_IN.current()}


@router.post("/brains/{brain_id}/sign-in")
def sign_in(brain_id: str, request: Request) -> dict[str, Any]:
    admin = _require_admin(request)
    brain = _brain(brain_id)
    try:
        state = SIGN_IN.start(brain)
    except BrainError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from None
    request.app.state.audit.record(admin.username, "ai.brain.sign_in", brain_id, "sign-in started")
    return state


@router.get("/brains/sign-in")
def sign_in_state() -> dict[str, Any] | None:
    return SIGN_IN.current()


@router.post("/brains/sign-in/code")
def sign_in_code(body: CodeIn, request: Request) -> dict[str, Any]:
    _require_admin(request)
    try:
        return SIGN_IN.send_code(body.code)
    except BrainError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from None


@router.post("/brains/sign-in/cancel")
def sign_in_cancel(request: Request) -> dict[str, str]:
    _require_admin(request)
    SIGN_IN.cancel()
    return {"state": "cancelled"}


@router.post("/brains/{brain_id}/sign-out")
def brain_sign_out(brain_id: str, request: Request) -> dict[str, str]:
    admin = _require_admin(request)
    brain = _brain(brain_id)
    try:
        sign_out(brain)
    except BrainError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from None
    request.app.state.audit.record(admin.username, "ai.brain.sign_out", brain_id, "signed out")
    return {"state": "signed out"}
