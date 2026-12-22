"""Sign a profile in to Claude Code or Antigravity from the app, without a terminal.

The app runs the official CLI's own sign-in command for the profile being served, with that profile's
login folder: `claude auth login --claudeai` (its CLAUDE_CONFIG_DIR) or `agy login` (its own HOME). The
CLI starts a sign-in page that calls back to the CLI itself on localhost. Instead of letting the CLI open a
browser window on its own, the app catches the page's address (BROWSER and xdg-open point at a tiny
script that writes it to a file) and the front end opens it in the browser the person is using. They sign
in there with their own account; the CLI receives the result and saves the login itself. The app never
sees a password, code or token, and the page's address is only accepted from Anthropic's or Google's
sign-in sites.

After the sign-in, the usual status check runs, including the check that refuses a profile signed in
with the same account as another profile.
"""

import contextvars
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

from .. import profiles
from ..llm import antigravity, claude_code

KINDS = ("claude_code", "antigravity")
TIMEOUT_SECONDS = 10 * 60
# Where a sign-in page may be: Anthropic's and Google's own sign-in sites.
SIGNIN_HOSTS = {
    "claude_code": {"claude.ai", "claude.com", "platform.claude.com", "console.anthropic.com"},
    "antigravity": {"accounts.google.com"},
}
_URL = re.compile(r"https://[^\s\"'<>]+")


class SignInError(Exception):
    """Message is safe to show in the UI."""


@dataclass
class _Session:
    kind: str
    proc: subprocess.Popen
    folder: Path
    url_file: Path
    started: float = field(default_factory=time.monotonic)
    printed: list = field(default_factory=list)  # addresses the CLI printed (a fallback when no browser was asked)
    state: str = "waiting"  # waiting | done | failed | cancelled
    message: str | None = None
    shared_account: bool = False


_sessions: dict[tuple[str, str], _Session] = {}
_lock = threading.Lock()


def _key(kind: str) -> tuple[str, str]:
    p = profiles.current() or {}
    return (p.get("id") or "", kind)


def _safe_url(kind: str, text: str | None) -> str | None:
    for candidate in _URL.findall(text or ""):
        u = urlparse(candidate.rstrip(".,)"))
        if u.scheme == "https" and u.hostname in SIGNIN_HOSTS[kind]:
            return u.geturl()
    return None


def _catcher(folder: Path, url_file: Path) -> Path:
    """A script that writes the sign-in address to a file instead of opening a browser. Used as BROWSER
    and as xdg-open, so the CLI doesn't open its own window."""
    shim = folder / "bin"
    shim.mkdir()
    script = shim / "xdg-open"
    script.write_text(f"#!/bin/sh\nprintf '%s\\n' \"$1\" >> {shlex.quote(str(url_file))}\n", encoding="utf-8")
    script.chmod(0o700)
    return shim


def _command(kind: str) -> tuple[list[str], dict, Path]:
    if kind == "claude_code":
        cli = claude_code.find_cli()
        if not cli:
            raise SignInError("Claude Code isn't installed (no `claude` command found).")
        return [cli, "auth", "login", "--claudeai"], claude_code.child_env(), claude_code._work_dir()
    if not antigravity.allowed():
        raise SignInError(antigravity.NOT_ALLOWED)
    cli = antigravity.find_cli()
    if not cli:
        raise SignInError(f"The Antigravity CLI isn't installed. In a terminal, run `{antigravity.INSTALL_COMMAND}`.")
    if os.name == "posix" and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")) and sys.platform != "darwin":
        raise SignInError("The app was started without a desktop session, so Antigravity can't use a browser sign-in. "
                          f"In a terminal, run `{antigravity.login_command()}`.")
    home = antigravity.own_home()
    return [cli, "login"], antigravity.child_env(home), antigravity.work_dir(home)


def start(kind: str) -> dict:
    if kind not in KINDS:
        raise SignInError("Unknown sign-in.")
    key = _key(kind)
    with _lock:
        live = _sessions.get(key)
        if live and live.state == "waiting" and live.proc.poll() is None:
            return _describe(live)
        cmd, env, cwd = _command(kind)
        folder = Path(tempfile.mkdtemp(prefix="celpip-signin-"))
        url_file = folder / "url.txt"
        if os.name == "posix":
            shim = _catcher(folder, url_file)
            env = {**env, "BROWSER": str(shim / "xdg-open"), "PATH": f"{shim}{os.pathsep}{env.get('PATH', '')}"}
        try:
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    text=True, env=env, cwd=cwd, start_new_session=True)
        except OSError as e:
            shutil.rmtree(folder, ignore_errors=True)
            raise SignInError(f"Couldn't start the sign-in: {e}") from e
        session = _Session(kind=kind, proc=proc, folder=folder, url_file=url_file)
        _sessions[key] = session
    # The watcher runs as this profile (its login folder and status checks).
    ctx = contextvars.copy_context()
    threading.Thread(target=ctx.run, args=(_watch, session), daemon=True).start()
    return _describe(session)


def _watch(session: _Session) -> None:
    proc = session.proc

    def read():
        for line in proc.stdout:
            if len(session.printed) < 20 and _safe_url(session.kind, line):
                session.printed.append(_safe_url(session.kind, line))

    threading.Thread(target=read, daemon=True).start()
    try:
        code = proc.wait(timeout=TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        _stop(proc)
        if session.state == "waiting":
            session.state, session.message = "failed", "The sign-in timed out. Try again."
        _cleanup(session)
        return
    if session.state == "cancelled":
        _cleanup(session)
        return
    info = _fresh_status(session.kind)
    if code == 0 and info.get("ready"):
        session.state, session.message = "done", None
    else:
        session.state = "failed"
        session.shared_account = bool(info.get("shared_account"))
        session.message = info.get("problem") if (code == 0 or session.shared_account) else (
            "The sign-in didn't finish. Try again, and complete it in the browser tab that opens.")
    _cleanup(session)


def _fresh_status(kind: str) -> dict:
    if kind == "claude_code":
        return claude_code.status(refresh=True)
    return antigravity.status(refresh=True)


def _stop(proc: subprocess.Popen) -> None:
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


def _cleanup(session: _Session) -> None:
    try:
        session.proc.stdin.close()
    except OSError:
        pass
    shutil.rmtree(session.folder, ignore_errors=True)


def _page(session: _Session) -> str | None:
    try:
        caught = _safe_url(session.kind, session.url_file.read_text(encoding="utf-8"))
    except OSError:
        caught = None
    if caught:
        return caught
    # agy also prints the same callback page; Claude Code prints a different, paste-a-code page, so not that one.
    if session.kind == "antigravity" and session.printed:
        return session.printed[0]
    return None


def _describe(session: _Session) -> dict:
    out = {"kind": session.kind, "state": session.state, "message": session.message,
           "shared_account": session.shared_account, "url": None,
           "terminal_command": claude_code.login_command() + " (then /login)" if session.kind == "claude_code"
           else antigravity.login_command()}
    if session.state == "waiting":
        out["url"] = _page(session)
        out["seconds"] = int(time.monotonic() - session.started)
    return out


def state(kind: str) -> dict:
    session = _sessions.get(_key(kind))
    if not session:
        return {"kind": kind, "state": "none", "url": None, "message": None, "shared_account": False}
    return _describe(session)


def cancel(kind: str) -> dict:
    session = _sessions.get(_key(kind))
    if session and session.state == "waiting":
        session.state = "cancelled"
        _stop(session.proc)
    return state(kind)


def sign_out(kind: str) -> dict:
    """Sign this profile's own login out (for example, after signing in with an account another profile
    uses). Never the computer's own sign-in: that one is managed outside the app."""
    if kind == "claude_code":
        own = profiles.claude_config_dir()
        cli = claude_code.find_cli()
        if own is None or not cli:
            raise SignInError("This profile uses this computer's own Claude sign-in; the app doesn't sign it out.")
        cmd, env, cwd = [cli, "auth", "logout"], claude_code.child_env(), claude_code._work_dir()
    elif kind == "antigravity":
        home = antigravity.own_home()
        cli = antigravity.find_cli()
        if home is None or not cli:
            raise SignInError("This profile uses this computer's own Google sign-in; the app doesn't sign it out.")
        cmd, env, cwd = [cli, "logout"], antigravity.child_env(home), antigravity.work_dir(home)
    else:
        raise SignInError("Unknown sign-in.")
    try:
        subprocess.run(cmd, capture_output=True, text=True, timeout=60, env=env, cwd=cwd, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as e:
        raise SignInError(f"Couldn't sign out: {e}") from e
    _sessions.pop(_key(kind), None)
    return _fresh_status(kind)
