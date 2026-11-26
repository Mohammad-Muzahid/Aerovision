import pytest
from fastapi.testclient import TestClient

from backend.main import create_app

PW = "correct-horse-battery"


@pytest.fixture
def app_auth(settings, cameras):
    s = settings.model_copy(update={"auth_enabled": True})
    with TestClient(create_app(s, cameras)) as c:
        yield c


def test_everything_needs_sign_in_except_health_and_auth(app_auth):
    c = app_auth
    assert c.get("/health").status_code == 200
    assert c.get("/api/v1/cameras").status_code == 401
    assert c.get("/api/v1/cameras/x/stream").status_code == 401
    me = c.get("/api/v1/auth/me").json()
    assert me == {
        "authenticated": False,
        "username": None,
        "role": None,
        "setup_required": True,
        "auth": True,
    }


def test_first_admin_setup_then_roles(app_auth, tmp_path):
    c = app_auth
    assert c.post("/api/v1/auth/setup", json={"username": "ops", "password": "short"}).status_code == 422
    r = c.post("/api/v1/auth/setup", json={"username": "Admin", "password": PW})
    assert r.status_code == 200 and r.json()["role"] == "admin"
    assert c.post("/api/v1/auth/setup", json={"username": "other", "password": PW}).status_code == 409
    assert c.get("/api/v1/cameras").status_code == 200  # cookie set by setup
    users = tmp_path / "users.json"
    assert oct(users.stat().st_mode & 0o777) == "0o600"
    assert PW not in users.read_text()

    assert (
        c.post(
            "/api/v1/auth/users", json={"username": "viewer1", "password": PW, "role": "viewer"}
        ).status_code
        == 201
    )
    c.post("/api/v1/auth/logout")
    assert c.get("/api/v1/cameras").status_code == 401
    assert c.post("/api/v1/auth/login", json={"username": "viewer1", "password": PW}).status_code == 200
    assert c.get("/api/v1/cameras").status_code == 200
    assert c.post("/api/v1/incidents", json={"title": "Spill at gate"}).status_code == 403
    assert c.put("/api/v1/settings", json={"clear_after": 3}).status_code == 403
    assert c.get("/api/v1/security/audit").status_code == 403


def test_wrong_passwords_are_throttled_and_audited(app_auth):
    c = app_auth
    c.post("/api/v1/auth/setup", json={"username": "admin", "password": PW})
    c.post("/api/v1/auth/logout")
    for _ in range(5):
        assert (
            c.post("/api/v1/auth/login", json={"username": "admin", "password": "nope-nope-nope"}).status_code
            == 401
        )
    assert c.post("/api/v1/auth/login", json={"username": "admin", "password": PW}).status_code == 429
    actions = [e["action"] for e in c.app.state.audit.list()]
    assert actions.count("auth.login.failed") == 5 and "auth.login.blocked" in actions


def test_tampered_or_removed_user_cookie_is_rejected(app_auth):
    c = app_auth
    c.post("/api/v1/auth/setup", json={"username": "admin", "password": PW})
    cookie = c.cookies.get("av_session")
    c.cookies.clear()  # only the tampered cookie is sent (some test clients keep both under one name)
    c.cookies.set("av_session", cookie[:-2] + ("00" if not cookie.endswith("00") else "11"))
    assert c.get("/api/v1/cameras").status_code == 401


def test_last_admin_cannot_be_removed_or_demoted(app_auth):
    c = app_auth
    c.post("/api/v1/auth/setup", json={"username": "admin", "password": PW})
    assert c.put("/api/v1/auth/users/admin", json={"role": "viewer"}).status_code == 422
    assert c.delete("/api/v1/auth/users/admin").status_code == 422


def test_changes_are_audited_with_the_user(app_auth):
    c = app_auth
    c.post("/api/v1/auth/setup", json={"username": "admin", "password": PW})
    c.post("/api/v1/incidents", json={"title": "Bag left at B4", "severity": "high"})
    rows = c.get("/api/v1/security/audit").json()
    assert any(r["actor"] == "admin" and r["action"].startswith("POST /api/v1/incidents") for r in rows)
    assert all("password" not in str(r) for r in rows)
