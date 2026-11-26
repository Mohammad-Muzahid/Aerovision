"""Subscription brains, tested with stand-in programs: the real tools and accounts are never touched."""

import json
import stat
import time

import pytest

from ai import brains
from ai.agents.copilot import Copilot
from ai.tools.platform import PlatformContext
from tests.unit.test_ai import StubCameras, StubMonitor


@pytest.fixture(autouse=True)
def private_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("AEROVISION_BRAINS_DIR", str(tmp_path / "brains"))
    return tmp_path / "brains"


def fake(tmp_path, monkeypatch, name, body):
    p = tmp_path / f"fake-{name}"
    p.write_text("#!/bin/sh\n" + body)
    p.chmod(p.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv(f"{name.upper()}_BIN", str(p))
    return p


def test_claude_answers_with_its_own_tools_off_in_an_empty_folder(tmp_path, monkeypatch, private_dir):
    log = tmp_path / "seen.txt"
    fake(
        tmp_path,
        monkeypatch,
        "claude",
        f"""
echo "$@" > {log}; pwd >> {log}; echo "$CLAUDE_CONFIG_DIR" >> {log}; cat >> {log}
echo '{{"type":"result","is_error":false,"result":"Data shows: 2 cameras."}}'
""",
    )
    answer = brains.ask(brains.BRAINS["claude"], "SYSTEM", "Question: how many?")
    assert answer == "Data shows: 2 cameras."
    args, cwd, home, *stdin = log.read_text().splitlines()
    assert "--tools" in args and "--no-session-persistence" in args
    assert "aerovision-brain-" in cwd  # a fresh empty folder, not the project
    assert home == str(private_dir / "claude")  # AeroVision's own login, not the user's
    assert stdin == ["Question: how many?"]


def test_codex_reply_is_read_from_its_json_events():
    out = "\n".join(json.dumps(m) for m in [
        {"type": "thread.started", "thread_id": "t"},
        {"type": "item.completed", "item": {"type": "agent_message", "text": "Data shows: quiet."}},
        {"type": "turn.completed"},
    ])  # fmt: skip
    assert brains.parse(brains.BRAINS["codex"], out) == "Data shows: quiet."
    with pytest.raises(brains.BrainError, match="usage limit"):
        brains.parse(
            brains.BRAINS["codex"], json.dumps({"type": "turn.failed", "error": {"message": "usage limit"}})
        )
    assert "-s" in brains.command(brains.BRAINS["codex"], "x")  # read-only sandbox
    assert "read-only" in brains.command(brains.BRAINS["codex"], "x")


def test_an_error_or_empty_reply_is_reported_not_invented(tmp_path, monkeypatch):
    fake(
        tmp_path,
        monkeypatch,
        "claude",
        'echo \'{"type":"result","is_error":true,"result":"Not logged in"}\'\n',
    )
    with pytest.raises(brains.BrainError, match="Not logged in"):
        brains.ask(brains.BRAINS["claude"], "S", "Q")
    fake(tmp_path, monkeypatch, "claude", "echo 'oops' >&2; exit 3\n")
    with pytest.raises(brains.BrainError, match="oops"):
        brains.ask(brains.BRAINS["claude"], "S", "Q")


def test_not_installed_is_said_plainly(monkeypatch, tmp_path):
    monkeypatch.setenv("GEMINI_BIN", str(tmp_path / "missing"))
    info = brains.describe(brains.BRAINS["gemini"], "ollama")
    assert info["installed"] is False and info["signed_in"] is None
    with pytest.raises(brains.BrainError, match="not installed"):
        brains.ask(brains.BRAINS["gemini"], "S", "Q")


def test_sign_in_shows_the_tools_page_and_passes_a_code_on(tmp_path, monkeypatch, private_dir):
    fake(
        tmp_path,
        monkeypatch,
        "codex",
        f"""
echo "Open this page to sign in: https://auth.example.test/authorize?x=1"
read code; echo "$code" > {tmp_path / "code.txt"}; echo "Successfully logged in"
""",
    )
    flow = brains.SignIn()
    state = flow.start(brains.BRAINS["codex"])
    assert state["state"] == "open" and state["url"] == "https://auth.example.test/authorize?x=1"
    with pytest.raises(brains.BrainError):
        flow.send_code("a b")  # spaces: not a code
    flow.send_code("ABCD-1234")
    for _ in range(50):
        if (flow.current() or {}).get("state") == "done":
            break
        time.sleep(0.05)
    assert flow.current()["state"] == "done"
    assert (tmp_path / "code.txt").read_text().strip() == "ABCD-1234"
    assert 'cli_auth_credentials_store = "file"' in (private_dir / "codex" / "config.toml").read_text()


def test_sign_out_clears_only_aerovisions_folder(tmp_path, monkeypatch, private_dir):
    fake(tmp_path, monkeypatch, "claude", "exit 0\n")
    home = brains.home_of(brains.BRAINS["claude"])
    (home / "token").write_text("x")
    brains.sign_out(brains.BRAINS["claude"])
    assert home.is_dir() and not (home / "token").exists()
    with pytest.raises(brains.BrainError):
        brains.sign_out(brains.BRAINS["ollama"])


def test_copilot_gives_a_subscription_brain_the_live_facts_and_cites_them(monkeypatch):
    seen = {}

    def fake_ask(brain, system, prompt):
        seen.update(brain=brain.id, system=system, prompt=prompt)
        return "Data shows: no zones are set up."

    monkeypatch.setattr("ai.agents.copilot.ask_brain", fake_ask)
    ctx = PlatformContext(StubCameras(), StubMonitor(), None, None)
    answer = Copilot(None, ctx).ask_subscription("codex", "How busy are the zones?")  # type: ignore[arg-type]
    assert answer.answer == "Data shows: no zones are set up." and answer.model == "OpenAI Codex"
    assert seen["brain"] == "codex" and '"zones": []' in seen["prompt"]
    assert "cannot call tools" in seen["system"]
    assert ("tool", "get_zones") in [(c.kind, c.name) for c in answer.citations]
