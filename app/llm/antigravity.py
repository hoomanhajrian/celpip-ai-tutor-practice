"""Gemini through Google Antigravity: runs the official Antigravity CLI (`agy`) in headless mode
(`agy -p`), signed in with the user's own Google account (Free, Google AI Plus, Pro or Ultra). No
Google API key and no billing account.

Google's Antigravity terms allow running the unmodified CLI in headless mode, including calling it from
another program. They don't allow using its sign-in tokens in other software, or sharing one person's
plan between several people. So the app only runs `agy`, never touches its login (agy keeps it in the
system keyring), and only the profile that uses this computer's own sign-ins may use it: agy has one
Google login per computer account and no way to give another profile its own.

What Google does with what is sent: under the Antigravity terms, Google uses "Interactions" (prompts
and answers) to improve its products and models, and people at Google may review them, unless the user
turns that off in Antigravity's settings. The Settings page says so before anyone chooses this backend.

Each call sends one prompt on stdin (stream-json), constrains the answer with --json-schema, and runs
from an empty working folder of its own with every tool denied: no shell commands, file reads or
writes, web access or MCP tools. Slash commands are off. API-key and Google Cloud variables are
removed from the environment, so calls always use the signed-in Google plan. Afterwards the call's
conversation is deleted from agy's local history.
"""

import json
import os
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path

from .. import profiles

INSTALL_COMMAND = "curl -fsSL https://antigravity.google/cli/install.sh | bash"
LOGIN_COMMAND = "agy login"
TIMEOUT_SECONDS = 15 * 60
# Per-run settings, never saved: deny every tool, and trust only the app's own empty working folder.
DENY_ALL = ["read_file(*)", "write_file(*)", "read_url(*)", "execute_url(*)", "command(*)", "mcp(*)"]
# Removed from the CLI's environment: these would switch it from the Google sign-in to an API key or a
# Google Cloud project.
_ENV_DROP = ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GOOGLE_GEMINI_BASE_URL", "AGY_ADC_AUTH")
_FRAME = ("You are used as a text-only assistant by a CELPIP practice app. Do not use any tools, files, "
          "commands or web pages: answer only from the instructions and text below.\n\n")


class AntigravityError(Exception):
    """Message is safe to show in the UI."""


def find_cli() -> str | None:
    configured = os.getenv("CELPIP_AGY_CLI")
    if configured:
        return configured if Path(configured).is_file() else shutil.which(configured)
    found = shutil.which("agy")
    if found:
        return found
    fallback = Path.home() / ".local" / "bin" / "agy"
    return str(fallback) if fallback.is_file() else None


def work_dir() -> Path:
    """An empty folder outside the project, so no AGENTS.md / GEMINI.md from a repository is picked up."""
    base = os.getenv("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    path = Path(base) / "celpip-claude-tutor-practice" / "antigravity"
    path.mkdir(parents=True, exist_ok=True)
    return path


def child_env() -> dict:
    return {k: v for k, v in os.environ.items() if k not in _ENV_DROP}


def run_settings() -> str:
    return json.dumps({
        "toolPermission": "strict",
        "agentMode": "",
        "permissions": {"deny": DENY_ALL},
        "enableTerminalSandbox": True,
        "allowNonWorkspaceAccess": False,
        "disableSlashCommands": True,
        "trustedWorkspaces": [str(work_dir())],
    })


def allowed() -> bool:
    """Only the profile that uses this computer's own sign-ins (agy keeps one Google login per computer account)."""
    p = profiles.current()
    return bool(p is None or p.get("computer_login"))


NOT_ALLOWED = ("Gemini through Antigravity only works in the profile that uses this computer's own sign-ins. "
               "Antigravity keeps one Google sign-in for this computer account, and Google doesn't allow sharing "
               "one person's plan. Use Claude with your own Claude account in this profile.")

_status_cache: tuple[float, dict] | None = None
_status_lock = threading.Lock()


def status(refresh: bool = False) -> dict:
    """Is agy installed and signed in? Cached for 60 s. Runs `agy --version` and `agy login --status`;
    neither sends a model request."""
    global _status_cache
    if not allowed():
        return {"found": None, "version": None, "logged_in": None, "ready": False, "allowed": False,
                "problem": NOT_ALLOWED, "install_command": INSTALL_COMMAND, "login_command": LOGIN_COMMAND}
    with _status_lock:
        if not refresh and _status_cache and time.monotonic() - _status_cache[0] < 60:
            return _status_cache[1]
        info = _check_status()
        _status_cache = (time.monotonic(), info)
        return info


def _check_status() -> dict:
    info = {"found": False, "version": None, "logged_in": False, "ready": False, "allowed": True, "problem": None,
            "install_command": INSTALL_COMMAND, "login_command": LOGIN_COMMAND}
    cli = find_cli()
    if not cli:
        info["problem"] = (f"The Antigravity CLI isn't installed (no `agy` command found). In a terminal, run "
                           f"`{INSTALL_COMMAND}`, then `{LOGIN_COMMAND}`. Or set CELPIP_AGY_CLI in .env to its path.")
        return info
    info["found"] = True
    env = child_env()
    try:
        out = subprocess.run([cli, "--version"], capture_output=True, text=True, timeout=30, env=env,
                             stdin=subprocess.DEVNULL, cwd=work_dir())
        m = re.search(r"\d+\.\d+\.\d+", out.stdout or out.stderr or "")
        info["version"] = m.group(0) if m else None
        login = subprocess.run([cli, "login", "--status"], capture_output=True, text=True, timeout=30, env=env,
                               stdin=subprocess.DEVNULL, cwd=work_dir())
    except (OSError, subprocess.SubprocessError) as e:
        info["problem"] = f"Couldn't run the Antigravity CLI: {e}"
        return info
    info["logged_in"] = login.returncode == 0
    if not info["logged_in"]:
        info["problem"] = (f"The Antigravity CLI isn't signed in. In a terminal, run `{LOGIN_COMMAND}` and sign in "
                           "with your Google account, then press Test connection.")
    info["ready"] = info["problem"] is None
    return info


def require_ready() -> dict:
    if not allowed():
        raise AntigravityError(NOT_ALLOWED)
    info = status()
    if not info["ready"]:
        info = status(refresh=True)  # the user may have just fixed it
    if not info["ready"]:
        raise AntigravityError(info["problem"])
    return info


_models_cache: tuple[float, list] | None = None


def parse_models(text: str) -> list[dict]:
    """`agy models` prints one model a line: the slug, a tab (or, in Google's docs, two or more spaces),
    then its display name. Other lines ("Fetching available models...") are skipped."""
    out = []
    for line in (text or "").splitlines():
        parts = re.split(r"\t+|\s{2,}", line.strip(), maxsplit=1)
        slug = parts[0].strip()
        if re.fullmatch(r"[a-z0-9][a-z0-9.\-]*", slug) and "-" in slug:
            out.append({"id": slug, "name": parts[1].strip() if len(parts) > 1 else slug})
    return out


def models(refresh: bool = False) -> list[dict]:
    """The models this Google account can use (they depend on the plan)."""
    global _models_cache
    require_ready()
    if not refresh and _models_cache and time.monotonic() - _models_cache[0] < 600:
        return _models_cache[1]
    try:
        out = subprocess.run([find_cli(), "models"], capture_output=True, text=True, timeout=60, env=child_env(),
                             stdin=subprocess.DEVNULL, cwd=work_dir())
    except (OSError, subprocess.SubprocessError) as e:
        raise AntigravityError(f"Couldn't list Antigravity models: {e}") from e
    found = parse_models(out.stdout)
    if out.returncode != 0 or not found:
        raise AntigravityError(_error_message((out.stderr or out.stdout or "no models listed").strip()))
    _models_cache = (time.monotonic(), found)
    return found


def _error_message(text: str) -> str:
    lower = text.lower()
    if re.search(r"authentication required|not signed in|not logged in|unauthenticated|sign in again", lower):
        return (f"The Antigravity CLI isn't signed in. In a terminal, run `{LOGIN_COMMAND}`, then try again. "
                f"Details: {text[:300]}")
    if re.search(r"quota|rate limit|resource.?exhausted|429|usage limit|limit reached|weekly limit", lower):
        return (f"Your Google plan's Antigravity usage limit has been reached ({text[:200]}). Wait until it "
                "refreshes, or switch to another model or to Claude in Settings.")
    if "invalid model" in lower or "model selection" in lower:
        return "Antigravity doesn't offer the chosen model to this account. Pick another model in Settings."
    if "trust" in lower:
        return (f"Antigravity doesn't trust the app's working folder. In a terminal, run `cd \"{work_dir()}\" && agy`, "
                f"confirm that you trust the folder, then quit and try again. Details: {text[:200]}")
    return f"Antigravity error: {text[:500]}"


def forget(conversation_id) -> None:
    """Delete the call's conversation from agy's local history (`agy conversations clean`), so a user's
    essays don't pile up there; the app keeps its own copy. Best effort. (Google's own use of what was
    sent is governed by its terms and the Enable Telemetry setting, not by this.)"""
    if not conversation_id or not re.fullmatch(r"[A-Za-z0-9_\-]{1,128}", str(conversation_id)):
        return
    try:
        subprocess.run([find_cli(), "conversations", "clean", "--yes", str(conversation_id)], capture_output=True,
                       text=True, timeout=60, env=child_env(), stdin=subprocess.DEVNULL, cwd=work_dir())
    except (OSError, subprocess.SubprocessError):
        pass


def run(system: str, user: str, *, model: str | None, json_schema: dict | None = None) -> dict:
    """One headless call. Returns the CLI's result envelope (with `structured_output` when a schema is given)."""
    require_ready()
    cmd = [
        # Print mode with the prompt on stdin: `-p` takes the prompt as its value, so it is left empty here.
        find_cli(), "--print=",
        "--input-format", "stream-json",
        "--output-format", "stream-json",
        "--settings", run_settings(),
        "--disable-slash-commands",
        "--print-timeout", f"{TIMEOUT_SECONDS // 60}m",
    ]
    if model:
        cmd += ["--model", model]
    if json_schema is not None:
        cmd += ["--json-schema", json.dumps(json_schema)]
    prompt = f"{_FRAME}{system}\n\n----------\n\n{user}"
    line = json.dumps({"event": "user", "message": {"content": prompt}}) + "\n"
    try:
        proc = subprocess.run(cmd, input=line, capture_output=True, text=True, timeout=TIMEOUT_SECONDS + 60,
                              env=child_env(), cwd=work_dir())
    except subprocess.TimeoutExpired as e:
        raise AntigravityError("Antigravity took too long to answer (over 15 minutes). Please try again.") from e
    except OSError as e:
        raise AntigravityError(f"Couldn't start the Antigravity CLI: {e}") from e

    result = None
    for raw in (proc.stdout or "").splitlines():
        try:
            event = json.loads(raw)
        except ValueError:
            continue
        if isinstance(event, dict) and event.get("event") == "result":
            result = event["result"] if isinstance(event.get("result"), dict) else event
    if result is not None:
        forget(result.get("conversation_id"))
    if result is None:
        tail = (proc.stderr or proc.stdout or "").strip()[-400:]
        raise AntigravityError(_error_message(tail or f"no answer (exit code {proc.returncode})"))
    if result.get("status") != "SUCCESS":
        raise AntigravityError(_error_message(str(result.get("error") or result.get("status") or "unknown error")))
    return result
