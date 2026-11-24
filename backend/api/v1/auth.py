"""Sign-in, sign-out, first-run admin setup and user management."""

from typing import Any

from fastapi import APIRouter, HTTPException, Request, Response, status
from pydantic import BaseModel, Field

from backend.security.auth import COOKIE, SESSION_HOURS, AuthError, Role, Session

router = APIRouter(prefix="/auth", tags=["auth"])
LOOPBACK = {"127.0.0.1", "::1", "localhost", "testclient"}


class Credentials(BaseModel):
    username: str = Field(min_length=1, max_length=40)
    password: str = Field(min_length=1, max_length=200)


class NewUser(Credentials):
    role: Role = Role.VIEWER


class RoleIn(BaseModel):
    role: Role


def _session(request: Request) -> Session | None:
    session: Session | None = getattr(request.state, "session", None)
    return session


def _require_admin(request: Request) -> Session:
    s = _session(request)
    if s is None or s.role != Role.ADMIN:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admins only")
    return s


def _set_cookie(response: Response, token: str, request: Request) -> None:
    response.set_cookie(
        COOKIE, token, max_age=SESSION_HOURS * 3600, httponly=True, samesite="strict",
        secure=request.url.scheme == "https", path="/",
    )  # fmt: skip


@router.get("/me")
def me(request: Request) -> dict[str, Any]:
    if not request.app.state.auth_enabled:
        return {
            "authenticated": True,
            "username": "local",
            "role": "admin",
            "setup_required": False,
            "auth": False,
        }
    s = _session(request)
    return {
        "authenticated": s is not None,
        "username": s.username if s else None,
        "role": s.role.value if s else None,
        "setup_required": request.app.state.users.empty(),
        "auth": True,
    }


@router.post("/setup")
def setup(body: Credentials, request: Request, response: Response) -> dict[str, Any]:
    """Creates the first admin. Only while no user exists, and only from this machine."""
    users = request.app.state.users
    if not users.empty():
        raise HTTPException(status.HTTP_409_CONFLICT, "Setup is done; sign in instead")
    client = request.client.host if request.client else ""
    if client not in LOOPBACK:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "The first admin can only be created on this machine")
    try:
        users.add(body.username, body.password, Role.ADMIN)
    except AuthError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from None
    name = body.username.strip().lower()
    request.app.state.audit.record(name, "auth.setup", name, "first admin created")
    _set_cookie(response, request.app.state.sessions.issue(name, Role.ADMIN), request)
    return {"username": name, "role": "admin"}


@router.post("/login")
def login(body: Credentials, request: Request, response: Response) -> dict[str, Any]:
    sessions, audit = request.app.state.sessions, request.app.state.audit
    name = body.username.strip().lower()
    key = f"{name}@{request.client.host if request.client else ''}"
    if sessions.throttled(key):
        audit.record(name, "auth.login.blocked", key)
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many failed attempts; wait 5 minutes")
    role = request.app.state.users.verify(name, body.password)
    if role is None:
        sessions.failed(key)
        audit.record(name, "auth.login.failed", key)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong username or password")
    audit.record(name, "auth.login", key)
    _set_cookie(response, sessions.issue(name, role), request)
    return {"username": name, "role": role.value}


@router.post("/logout")
def logout(request: Request, response: Response) -> dict[str, bool]:
    s = _session(request)
    if s:
        request.app.state.audit.record(s.username, "auth.logout")
    response.delete_cookie(COOKIE, path="/")
    return {"ok": True}


@router.get("/users")
def users(request: Request) -> list[dict[str, str]]:
    _require_admin(request)
    result: list[dict[str, str]] = request.app.state.users.list()
    return result


@router.post("/users", status_code=status.HTTP_201_CREATED)
def add_user(body: NewUser, request: Request) -> dict[str, str]:
    admin = _require_admin(request)
    try:
        request.app.state.users.add(body.username, body.password, body.role)
    except AuthError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from None
    request.app.state.audit.record(admin.username, "user.add", body.username.lower(), body.role.value)
    return {"username": body.username.lower(), "role": body.role.value}


@router.put("/users/{username}")
def set_role(username: str, body: RoleIn, request: Request) -> dict[str, str]:
    admin = _require_admin(request)
    try:
        request.app.state.users.set_role(username, body.role)
    except KeyError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such user") from None
    except AuthError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from None
    request.app.state.audit.record(admin.username, "user.role", username, body.role.value)
    return {"username": username, "role": body.role.value}


@router.delete("/users/{username}", status_code=status.HTTP_204_NO_CONTENT)
def remove_user(username: str, request: Request) -> Response:
    admin = _require_admin(request)
    if username == admin.username:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "You cannot remove yourself")
    try:
        request.app.state.users.remove(username)
    except KeyError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such user") from None
    except AuthError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from None
    request.app.state.audit.record(admin.username, "user.remove", username)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
