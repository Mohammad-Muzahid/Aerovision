"""Sign-in, roles and sessions for the dashboard and API (Phase 9).

- Users live in ``data/users.json`` (owner-only): username, role, scrypt password hash with a random salt.
  No user exists at first; the first person to open the dashboard *on this machine* creates the admin.
- Roles: ``viewer`` (read only), ``operator`` (handles alerts and incidents, switches cameras, reviews VLM
  findings, asks the assistant), ``admin`` (settings, users, adding/removing cameras, calibration).
- Sessions: an HMAC-signed token in an HttpOnly, SameSite=Strict cookie, valid for ``SESSION_HOURS``.
  The signing key is ``data/secret.key`` (32 random bytes, owner-only), created on first start.
- Failed sign-ins are rate limited per username and address.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import threading
import time
from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path

SESSION_HOURS = 12
COOKIE = "av_session"
MAX_FAILURES = 5
FAILURE_WINDOW = 300.0
MIN_PASSWORD = 10
USERNAME_MIN, USERNAME_MAX = 3, 40


class Role(StrEnum):
    VIEWER = "viewer"
    OPERATOR = "operator"
    ADMIN = "admin"


RANK = {Role.VIEWER: 0, Role.OPERATOR: 1, Role.ADMIN: 2}


class AuthError(ValueError):
    pass


@dataclass(frozen=True)
class Session:
    username: str
    role: Role
    expires: float


def _hash(password: str, salt: bytes) -> str:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32).hex()


def _write_private(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(text)
    tmp.replace(path)


class UserStore:
    def __init__(self, path: Path) -> None:
        self._path = path
        self._lock = threading.Lock()
        self._users: dict[str, dict[str, str]] = {}
        if path.is_file():
            # fail closed: starting with no users would let anyone on this machine create a new admin
            try:
                self._users = json.loads(path.read_text())
                if not isinstance(self._users, dict) or not all("hash" in u for u in self._users.values()):
                    raise ValueError("unexpected shape")
            except (OSError, ValueError) as exc:
                raise RuntimeError(
                    f"{path} is unreadable ({exc}). Restore it from a backup (make restore) or, to reset all "
                    "users, move it away; the API will not start without it."
                ) from None

    def empty(self) -> bool:
        return not self._users

    def list(self) -> list[dict[str, str]]:
        with self._lock:
            return [
                {"username": u, "role": v["role"], "created_at": v["created_at"]}
                for u, v in sorted(self._users.items())
            ]

    def add(self, username: str, password: str, role: Role) -> None:
        username = username.strip().lower()
        if (
            not (USERNAME_MIN <= len(username) <= USERNAME_MAX)
            or not username.replace(".", "").replace("-", "").replace("_", "").isalnum()
        ):
            raise AuthError("Username: 3 to 40 letters, digits, dots, dashes or underscores")
        if len(password) < MIN_PASSWORD:
            raise AuthError(f"Password: at least {MIN_PASSWORD} characters")
        with self._lock:
            if username in self._users:
                raise AuthError("That username exists")
            salt = secrets.token_bytes(16)
            self._users[username] = {
                "role": role.value, "salt": salt.hex(), "hash": _hash(password, salt),
                "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
            }  # fmt: skip
            self._save()

    def set_role(self, username: str, role: Role) -> None:
        with self._lock:
            if username not in self._users:
                raise KeyError(username)
            if self._users[username]["role"] == Role.ADMIN and role != Role.ADMIN and self._admins() == 1:
                raise AuthError("Keep at least one admin")
            self._users[username]["role"] = role.value
            self._save()

    def remove(self, username: str) -> None:
        with self._lock:
            if username not in self._users:
                raise KeyError(username)
            if self._users[username]["role"] == Role.ADMIN and self._admins() == 1:
                raise AuthError("Keep at least one admin")
            del self._users[username]
            self._save()

    def verify(self, username: str, password: str) -> Role | None:
        user = self._users.get(username.strip().lower())
        if user is None:
            _hash(password, b"0" * 16)  # same work either way: do not reveal which usernames exist
            return None
        ok = hmac.compare_digest(_hash(password, bytes.fromhex(user["salt"])), user["hash"])
        return Role(user["role"]) if ok else None

    def role_of(self, username: str) -> Role | None:
        user = self._users.get(username)
        return Role(user["role"]) if user else None

    def _admins(self) -> int:
        return sum(1 for v in self._users.values() if v["role"] == Role.ADMIN)

    def _save(self) -> None:
        _write_private(self._path, json.dumps(self._users, indent=2) + "\n")


class Sessions:
    def __init__(self, key_path: Path, secret: str = "") -> None:
        if secret:
            self._key = secret.encode()
        elif key_path.is_file():
            self._key = key_path.read_bytes()
        else:
            self._key = secrets.token_bytes(32)
            key_path.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(key_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "wb") as f:
                f.write(self._key)
        self._failures: dict[str, deque[float]] = defaultdict(deque)

    def issue(self, username: str, role: Role) -> str:
        payload = base64.urlsafe_b64encode(
            json.dumps({"u": username, "r": role.value, "e": time.time() + SESSION_HOURS * 3600}).encode()
        ).decode()
        return f"{payload}.{self._sign(payload)}"

    def read(self, token: str | None) -> Session | None:
        if not token or "." not in token:
            return None
        payload, sig = token.rsplit(".", 1)
        if not hmac.compare_digest(sig, self._sign(payload)):
            return None
        try:
            data = json.loads(base64.urlsafe_b64decode(payload.encode()))
            session = Session(data["u"], Role(data["r"]), float(data["e"]))
        except (ValueError, KeyError):
            return None
        return session if session.expires > time.time() else None

    def throttled(self, key: str) -> bool:
        q = self._failures[key]
        while q and time.monotonic() - q[0] > FAILURE_WINDOW:
            q.popleft()
        return len(q) >= MAX_FAILURES

    def failed(self, key: str) -> None:
        self._failures[key].append(time.monotonic())

    def _sign(self, payload: str) -> str:
        return hmac.new(self._key, payload.encode(), hashlib.sha256).hexdigest()


def required_role(method: str, path: str) -> Role | None:  # noqa: PLR0911
    """The minimum role for a request; None means public."""
    if path in {"/health", "/ready"} or path.startswith("/api/v1/auth/"):
        return None
    if path == "/api/v1/edge/ingest" and method == "POST":
        return None  # edge nodes: checked by node token (and mutual TLS) in the route, not by session
    if not path.startswith("/api/") and path != "/metrics":
        return None  # dashboard files (served separately in production)
    if method in {"GET", "HEAD", "OPTIONS"}:
        return Role.ADMIN if path.startswith("/api/v1/security") else Role.VIEWER
    admin_paths = ("/api/v1/settings", "/api/v1/calibration", "/api/v1/security", "/api/v1/spatial/layout")
    if path.startswith(admin_paths):
        return Role.ADMIN
    if path.rstrip("/") == "/api/v1/cameras" or (method == "DELETE" and path.startswith("/api/v1/cameras/")):
        return Role.ADMIN  # adding and removing cameras
    return Role.OPERATOR
