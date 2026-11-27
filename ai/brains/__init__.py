"""The AI brain the assistant thinks with: the local Ollama model, or a command-line tool signed in with your
own subscription (Claude Code, OpenAI Codex, Gemini CLI).

Same approach as the Jarvis voice agent's AI Brain page:
- AeroVision never sees a password or a token. Each tool signs in through its own official page and keeps
  its own login; AeroVision only starts the tool's sign-in, shows you the page, and asks the tool questions.
- Each tool is pointed, through its own documented setting, at a private folder
  (``~/.aerovision/brains/<id>``), so signing AeroVision in or out never touches the same tool used elsewhere.
- The tool answers with every built-in tool switched off (no shell, no files): it sees only the question and
  the live figures AeroVision gives it. Camera images never go to a subscription brain; scene review (VLM) and
  runbook search stay on the local Ollama models.
"""

# ruff: noqa: S603  (every program and argument list here is fixed in BRAINS, never taken from a request)
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ANSWER_TIMEOUT = 180.0
SIGN_IN_TIMEOUT = 600.0
EXTRA_DIRS = [
    Path.home() / ".local/bin",
    Path("/opt/homebrew/bin"),
    Path("/usr/local/bin"),
    Path.home() / ".npm-global/bin",
]
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
URL = re.compile(r"https://[^\s\"'<>)\]]+")
DEVICE_CODE = re.compile(r"\b(?:code|enter)\b[^A-Z0-9]{0,40}\b([A-Z0-9]{4}-[A-Z0-9]{4,5})\b", re.IGNORECASE)


class BrainError(RuntimeError):
    pass


@dataclass(frozen=True)
class Brain:
    id: str
    label: str
    by: str
    plan: str
    bin: str = ""  # empty: not a command-line tool (Ollama)
    install: str = ""
    site: str = ""
    home_env: tuple[str, ...] = ()  # variables that move the tool's login into AeroVision's folder
    login: tuple[str, ...] = ()
    status: tuple[str, ...] = ()
    logout: tuple[str, ...] = ()
    login_files: tuple[str, ...] = ()  # signed in when one of these exists in the folder (no status command)
    signs_in_in_terminal: bool = False
    seed: dict[str, str] = field(default_factory=dict)


BRAINS: dict[str, Brain] = {
    b.id: b
    for b in (
        Brain(
            "ollama",
            "Ollama (local)",
            "runs on this computer, free",
            "no account",
            site="https://ollama.com/download",
            install="brew install ollama && make ai",
        ),
        Brain(
            "claude",
            "Claude Code",
            "Anthropic",
            "a Claude Pro or Max plan",
            bin="claude",
            install="curl -fsSL https://claude.ai/install.sh | bash",
            site="https://claude.com/product/claude-code",
            home_env=("CLAUDE_CONFIG_DIR",),
            login=("auth", "login", "--claudeai"),
            status=("auth", "status"),
            logout=("auth", "logout"),
        ),
        # file storage keeps the login in the folder rather than in the system keychain
        Brain(
            "codex",
            "OpenAI Codex",
            "OpenAI",
            "a ChatGPT Plus, Pro or Business plan",
            bin="codex",
            install="npm install -g @openai/codex",
            site="https://developers.openai.com/codex/cli",
            home_env=("CODEX_HOME",),
            login=("login",),
            status=("login", "status"),
            logout=("logout",),
            seed={"config.toml": 'cli_auth_credentials_store = "file"\n'},
        ),
        Brain(
            "gemini",
            "Gemini CLI",
            "Google",
            "a Google account (free tier) or a Gemini plan",
            bin="gemini",
            install="npm install -g @google/gemini-cli",
            site="https://github.com/google-gemini/gemini-cli",
            home_env=("GEMINI_CLI_HOME",),
            login_files=(".gemini/oauth_creds.json", ".gemini/gemini-credentials.json"),
            signs_in_in_terminal=True,
        ),
    )
}


def brains_dir() -> Path:
    return Path(os.environ.get("AEROVISION_BRAINS_DIR") or Path.home() / ".aerovision" / "brains")


def home_of(brain: Brain) -> Path:
    d = brains_dir() / brain.id
    d.mkdir(parents=True, exist_ok=True, mode=0o700)
    for name, text in brain.seed.items():
        p = d / name
        if not p.exists():
            fd = os.open(p, os.O_WRONLY | os.O_CREAT, 0o600)
            with os.fdopen(fd, "w") as f:
                f.write(text)
    return d


def env_for(brain: Brain) -> dict[str, str]:
    env = {**os.environ, "NO_COLOR": "1"}
    if brain.home_env:
        home = str(home_of(brain))
        env.update({k: home for k in brain.home_env})
        if brain.id == "gemini":
            env["GEMINI_FORCE_FILE_STORAGE"] = "true"
    return env


def which(name: str) -> str | None:
    override = os.environ.get(f"{name.upper()}_BIN")
    if override:
        return override if Path(override).is_file() else None
    path = os.pathsep.join([*(str(d) for d in EXTRA_DIRS), os.environ.get("PATH", "")])
    return shutil.which(name, path=path)


def _run(
    brain: Brain, args: tuple[str, ...], timeout: float = 15.0
) -> subprocess.CompletedProcess[str] | None:
    exe = which(brain.bin)
    if exe is None:
        return None
    try:
        return subprocess.run(
            [exe, *args],
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env_for(brain),
            stdin=subprocess.DEVNULL,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None


def signed_in(brain: Brain) -> bool | None:  # noqa: PLR0911
    """True or False, or None when the tool cannot tell."""
    if brain.status:
        r = _run(brain, brain.status)
        if r is None:
            return None
        text = r.stdout + r.stderr
        if brain.id == "claude":
            try:
                return bool(json.loads(r.stdout).get("loggedIn"))
            except ValueError:
                return None
        if re.search(r"not (logged|signed) in|unauthenticated|no (account|credentials)", text, re.IGNORECASE):
            return False
        return r.returncode == 0
    if brain.login_files:
        home = home_of(brain)
        return any((home / f).is_file() and (home / f).stat().st_size > 2 for f in brain.login_files)  # noqa: PLR2004
    return None


def describe(brain: Brain, active: str) -> dict[str, Any]:
    out: dict[str, Any] = {
        "id": brain.id,
        "label": brain.label,
        "by": brain.by,
        "plan": brain.plan,
        "install": brain.install,
        "site": brain.site,
        "active": brain.id == active,
        "local": not brain.bin,
        "signs_in_in_terminal": brain.signs_in_in_terminal,
    }
    if not brain.bin:
        return out | {"installed": True, "signed_in": None}
    installed = which(brain.bin) is not None
    if brain.signs_in_in_terminal:  # the tool signs in on its own screen, with AeroVision's folder set
        env = " ".join(f"{k}='{home_of(brain)}'" for k in brain.home_env)
        out["terminal_command"] = f"{env} GEMINI_FORCE_FILE_STORAGE=true {brain.bin}"
    return out | {"installed": installed, "signed_in": signed_in(brain) if installed else None}


# ── sign-in ─────────────────────────────────────────────────────────────────────────────────────────────
class SignIn:
    """One sign-in at a time: starts the tool's own login, finds the sign-in address it prints, and passes
    on a code the page shows. The browser page is opened by the dashboard."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._proc: subprocess.Popen[str] | None = None
        self.state: dict[str, Any] | None = None

    def start(self, brain: Brain) -> dict[str, Any]:
        if not brain.bin or not brain.login:
            raise BrainError(
                f"{brain.label} signs in inside its own screen: run `{brain.bin}` in a terminal."
            )
        exe = which(brain.bin)
        if exe is None:
            raise BrainError(f"{brain.label} is not installed. Install it first: {brain.install}")
        self.cancel()
        proc = subprocess.Popen(
            [exe, *brain.login],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            env=env_for(brain) | {"BROWSER": "/usr/bin/true"},  # the dashboard opens the page, once
        )
        state: dict[str, Any] = {
            "id": brain.id,
            "state": "starting",
            "url": "",
            "code": "",
            "message": "Starting the sign-in…",
        }
        with self._lock:
            self._proc, self.state = proc, state
        threading.Thread(target=self._read, args=(proc, state), daemon=True).start()
        timer = threading.Timer(SIGN_IN_TIMEOUT, self._expire, args=(proc, state))
        timer.daemon = True  # never keeps the API from shutting down
        timer.start()
        deadline = time.monotonic() + 10
        while state["state"] == "starting" and time.monotonic() < deadline:
            time.sleep(0.2)
        return dict(state)

    def _read(self, proc: subprocess.Popen[str], state: dict[str, Any]) -> None:
        text = ""
        for line in proc.stdout or ():
            text = (text + ANSI.sub("", line))[-8000:]
            if not state["code"] and (m := DEVICE_CODE.search(text)):
                state["code"] = m.group(1).upper()
            if not state["url"] and (u := URL.search(text)):
                state.update(url=u.group(0), state="open")
            if state["url"]:
                state["message"] = (
                    f"Type this code on the sign-in page: {state['code']}"
                    if state["code"]
                    else "Choose your account on the sign-in page. If the page shows a code, paste it here."
                )
        code = proc.wait()
        if state["state"] != "failed":
            last = [ln for ln in text.strip().splitlines() if ln.strip()]
            state.update(
                state="done" if code == 0 else "failed",
                message="Signed in." if code == 0 else (last[-1] if last else "The sign-in stopped.")[:200],
            )

    def _expire(self, proc: subprocess.Popen[str], state: dict[str, Any]) -> None:
        if proc.poll() is None:
            proc.kill()
            state.update(state="failed", message="The sign-in timed out. Try again.")

    def send_code(self, code: str) -> dict[str, Any]:
        code = code.strip()
        with self._lock:
            proc, state = self._proc, self.state
        if proc is None or state is None or state["state"] != "open" or proc.stdin is None:
            raise BrainError("No sign-in is waiting for a code.")
        if not re.fullmatch(r"[\x21-\x7e]{4,600}", code):
            raise BrainError("That code does not look right.")
        proc.stdin.write(code + "\n")
        proc.stdin.flush()
        state["message"] = "Code sent. Finishing the sign-in…"
        return dict(state)

    def cancel(self) -> None:
        with self._lock:
            proc, self._proc, self.state = self._proc, None, None
        if proc is not None and proc.poll() is None:
            proc.kill()

    def current(self) -> dict[str, Any] | None:
        return dict(self.state) if self.state else None


def sign_out(brain: Brain) -> None:
    if not brain.bin:
        raise BrainError("Ollama has no sign-in.")
    if brain.logout:
        _run(brain, brain.logout, timeout=20)
    home = home_of(brain)
    if home.parent == brains_dir():  # only ever AeroVision's own folder for the tool
        shutil.rmtree(home, ignore_errors=True)
    home_of(brain)


# ── asking ──────────────────────────────────────────────────────────────────────────────────────────────
def command(brain: Brain, system: str) -> list[str]:
    """Arguments for one answer, read from standard input, with the tool's own tools switched off."""
    if brain.id == "claude":
        return [
            "-p",
            "--output-format",
            "json",
            "--tools",
            "",
            "--no-session-persistence",
            "--strict-mcp-config",
            "--system-prompt",
            system,
        ]
    if brain.id == "codex":
        return ["exec", "--json", "--skip-git-repo-check", "--ephemeral", "-s", "read-only", "-"]
    if brain.id == "gemini":
        return ["-o", "json", "--approval-mode", "default", "-p", ""]
    raise BrainError(f"{brain.label} is not a command-line brain")


def parse(brain: Brain, out: str) -> str:
    if brain.id == "claude":
        data = json.loads(out)
        if data.get("is_error"):
            raise BrainError(str(data.get("result") or data.get("subtype") or "Claude failed")[:300])
        return str(data.get("result", ""))
    if brain.id == "codex":
        texts = []
        for line in out.splitlines():
            try:
                m = json.loads(line)
            except ValueError:
                continue
            item = m.get("item") or {}
            if m.get("type") == "item.completed" and item.get("type") == "agent_message":
                texts.append(str(item.get("text", "")))
            elif m.get("type") in {"turn.failed", "error"}:
                raise BrainError(
                    str((m.get("error") or {}).get("message") or m.get("message") or "Codex failed")[:300]
                )
        return "\n\n".join(t.strip() for t in texts if t.strip())
    data = json.loads(out[out.index("{") :])
    if data.get("error"):
        raise BrainError(str(data["error"].get("message", "Gemini failed"))[:300])
    return str(data.get("response", ""))


def ask(brain: Brain, system: str, prompt: str) -> str:
    exe = which(brain.bin)
    if exe is None:
        raise BrainError(f"{brain.label} is not installed. Open Settings → AI brain to set it up.")
    args = command(brain, system)
    stdin = prompt if brain.id == "claude" else f"<instructions>\n{system}\n</instructions>\n\n{prompt}"
    with tempfile.TemporaryDirectory(prefix="aerovision-brain-") as empty:  # nothing for the tool to look at
        try:
            r = subprocess.run(
                [exe, *args],
                input=stdin,
                capture_output=True,
                text=True,
                timeout=ANSWER_TIMEOUT,
                env=env_for(brain),
                cwd=empty,
                check=False,
            )
        except subprocess.TimeoutExpired:
            raise BrainError(f"{brain.label} did not answer within {int(ANSWER_TIMEOUT)} s") from None
    try:
        text = parse(brain, r.stdout)
    except (ValueError, KeyError):
        detail = (r.stderr or r.stdout).strip().splitlines()
        raise BrainError(
            f"{brain.label}: {(detail[-1] if detail else f'stopped (code {r.returncode})')[:300]}"
        ) from None
    if not text.strip():
        raise BrainError(f"{brain.label} returned no answer. Is it signed in? (Settings → AI brain)")
    return text
