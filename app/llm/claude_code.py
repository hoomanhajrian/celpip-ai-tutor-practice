"""Claude Code backend: runs the official `claude` CLI in headless mode (`claude -p`), signed in
with the user's own claude.ai subscription. Personal use only: Anthropic allows an end user to run
the unmodified Claude Code binary with their own subscription, but not to route other people's
requests through it. The app never reads or stores the Claude Code login; the CLI handles it.

Profiles: the profile that uses this computer's sign-in runs `claude` as usual. Every other profile runs
it with CLAUDE_CONFIG_DIR pointing at a folder of its own, so it has its own login (its own Claude
account), and the app refuses to run it if that login is the same account as another profile's.

Each call runs with no tools, no MCP servers, no user/project settings or hooks, no slash commands
and no saved session, from an empty working folder, with the rubric as the system prompt.
"""

import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path

from .. import db, profiles

MIN_VERSION = (2, 1, 280)  # oldest Claude Code that can use Opus 5.5
# Model choices offered in Settings for this backend (the CLI has no model-list command).
MODELS = ["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"]
TIMEOUT_SECONDS = 15 * 60


class ClaudeCodeError(Exception):
    """Message is safe to show in the UI."""


def _work_dir() -> Path:
    path = db.home() / "claude_code"
    path.mkdir(parents=True, exist_ok=True)
    return path


def find_cli() -> str | None:
    configured = os.getenv("CELPIP_CLAUDE_CLI")
    if configured:
        return configured if Path(configured).is_file() else shutil.which(configured)
    found = shutil.which("claude")
    if found:
        return found
    fallback = Path.home() / ".local" / "bin" / "claude"
    return str(fallback) if fallback.is_file() else None


_CURRENT = object()  # "the login of the profile being served"


def _own_dir(config_dir) -> Path | None:
    return profiles.claude_config_dir() if config_dir is _CURRENT else config_dir


def child_env(config_dir=_CURRENT) -> dict:
    """The environment for `claude`. API keys and tokens are removed so a call can only run on the
    claude.ai subscription, never bill an API account. Variables left over from a parent Claude Code
    session are removed too. A profile with its own login gets its own CLAUDE_CONFIG_DIR."""
    env = {}
    for key, value in os.environ.items():
        if key.startswith("ANTHROPIC_"):
            continue
        if (key.startswith("CLAUDE_") or key == "CLAUDECODE") and key != "CLAUDE_CONFIG_DIR":
            continue
        env[key] = value
    own = _own_dir(config_dir)
    if own:
        own.mkdir(parents=True, exist_ok=True)
        env["CLAUDE_CONFIG_DIR"] = str(own)
    return env


def login_command(config_dir=_CURRENT) -> str:
    """What to type in a terminal to sign in to Claude Code for the current profile."""
    own = _own_dir(config_dir)
    if not own:
        return "claude"
    if os.name == "nt":
        return f'$env:CLAUDE_CONFIG_DIR="{own}"; claude'
    return f'CLAUDE_CONFIG_DIR="{own}" claude'


def login_hint(config_dir=_CURRENT) -> str:
    own = _own_dir(config_dir)
    if not own:
        return "In a terminal, run `claude`, then type /login."
    return (f"This profile signs in with its own Claude account. In a terminal, run `{login_command(own)}`, "
            "then type /login and sign in with your own Claude account.")


def _parse_version(text: str) -> tuple | None:
    m = re.search(r"(\d+)\.(\d+)\.(\d+)", text or "")
    return tuple(int(x) for x in m.groups()) if m else None


_status_cache: dict[str, tuple[float, dict, str | None]] = {}  # per login folder: (time, info, account)
_status_lock = threading.Lock()


def status(refresh: bool = False) -> dict:
    """Is the CLI installed, recent enough, and signed in with a claude.ai plan? Cached for 60 s per
    profile login. Runs `claude --version` and `claude auth status`; neither sends a model request."""
    own = profiles.claude_config_dir()
    info, account = _cached_status(own, refresh)
    if info["ready"] and own and account:
        other = _same_account_as(own, account)
        if other:
            info = {**info, "ready": False, "shared_account": True, "problem": (
                f"This profile is signed in with the same Claude account as the profile {other}. Each person "
                f"needs their own Claude account. In a terminal, run `{login_command(own)}`, type /logout, "
                "then /login with your own account.")}
    return info


def _cached_status(own: Path | None, refresh: bool = False) -> tuple[dict, str | None]:
    key = str(own or "")
    with _status_lock:
        hit = _status_cache.get(key)
        if not refresh and hit and time.monotonic() - hit[0] < 60:
            return hit[1], hit[2]
        info, account = _check_status(own)
        _status_cache[key] = (time.monotonic(), info, account)
        return info, account


def _same_account_as(own: Path, account: str) -> str | None:
    """The name of another profile signed in with this same Claude account, if any. The account is
    compared in memory only; it is never stored or shown."""
    for p in profiles.all_profiles():
        other_dir = profiles.claude_config_dir(p)
        if other_dir == own:
            continue
        if other_dir is not None and not other_dir.exists():
            continue  # that profile never signed in to Claude Code
        _info, other_account = _cached_status(other_dir)
        if other_account and other_account == account:
            return p["name"]
    return None


def _check_status(own: Path | None = None) -> tuple[dict, str | None]:
    info = {"found": False, "version": None, "version_ok": False, "logged_in": False,
            "auth_method": None, "subscription": None, "ready": False, "problem": None,
            "own_login": own is not None, "login_command": login_command(own)}
    cli = find_cli()
    if not cli:
        info["problem"] = ("Claude Code isn't installed (no `claude` command found). Install it: in a terminal, run "
                           "`curl -fsSL https://claude.ai/install.sh | bash` (Windows PowerShell: "
                           "`irm https://claude.ai/install.ps1 | iex`), or run ./install.sh. Then sign in here. "
                           "If it's installed somewhere else, set CELPIP_CLAUDE_CLI in .env to its path.")
        return info, None
    info["found"] = True
    env = child_env(own)
    try:
        out = subprocess.run([cli, "--version"], capture_output=True, text=True, timeout=30, env=env)
        version = _parse_version(out.stdout)
        info["version"] = ".".join(map(str, version)) if version else None
        info["version_ok"] = bool(version and version >= MIN_VERSION)
        auth = subprocess.run([cli, "auth", "status"], capture_output=True, text=True, timeout=30, env=env,
                              cwd=_work_dir())
        data = json.loads(auth.stdout or "{}")
    except (OSError, subprocess.SubprocessError, ValueError) as e:
        info["problem"] = f"Couldn't run Claude Code: {e}"
        return info, None
    info["logged_in"] = bool(data.get("loggedIn"))
    info["auth_method"] = data.get("authMethod")
    info["subscription"] = data.get("subscriptionType")
    if not info["version_ok"]:
        info["problem"] = (f"Claude Code {info['version'] or '(unknown version)'} is too old. "
                           "Run `claude update` in a terminal.")
    elif not info["logged_in"]:
        info["problem"] = "Claude Code isn't signed in. " + login_hint(own)
    elif info["auth_method"] != "claude.ai":
        info["problem"] = (f"Claude Code is signed in with '{info['auth_method']}', not a claude.ai subscription. "
                           f"In a terminal, run `{login_command(own)}`, then /login with your Claude account.")
    info["ready"] = info["problem"] is None
    account = None
    if info["logged_in"]:  # kept in memory only, to spot two profiles on one account
        account = str(data.get("email") or "").strip().casefold() or None
    return info, account


def require_ready() -> dict:
    info = status()
    if not info["ready"]:
        info = status(refresh=True)  # the user may have just fixed it
    if not info["ready"]:
        raise ClaudeCodeError(info["problem"])
    return info


def _error_message(data: dict) -> str:
    text = str(data.get("result") or data.get("errors") or data.get("subtype") or "unknown error")
    code = data.get("api_error_status")
    lower = text.lower()
    if code == 429 or re.search(r"usage limit|hit your limit|limit reached|limit will reset|resets? at", lower):
        return (f"Your Claude plan's usage limit has been reached ({text.strip()}). Wait until it resets, "
                "or pick Sonnet in Settings → Model to use less of your allowance.")
    if "does not support this model" in lower or "claude update" in lower:
        return "Claude Code needs an update for this model. Run `claude update` in a terminal, then try again."
    if code in (401, 403) or "/login" in lower or "not logged in" in lower or "authenticat" in lower:
        return "Claude Code isn't signed in. " + login_hint() + " Details: " + text
    return f"Claude Code error: {text}"


def run(system: str, user: str, *, model: str, effort: str, json_schema: dict | None = None) -> dict:
    """One headless call. Returns the CLI's JSON result (with `structured_output` when a schema is given)."""
    require_ready()
    cli = find_cli()
    work = _work_dir()
    with tempfile.NamedTemporaryFile("w", suffix=".txt", dir=work, delete=False, encoding="utf-8") as f:
        f.write(system)
        system_file = f.name
    cmd = [
        cli, "-p",
        "--output-format", "json",
        "--system-prompt-file", system_file,
        "--model", model,
        "--effort", effort,
        "--tools", "",
        "--strict-mcp-config",
        "--setting-sources", "",
        "--disable-slash-commands",
        "--no-session-persistence",
    ]
    if json_schema is not None:
        cmd += ["--json-schema", json.dumps(json_schema)]
    try:
        proc = subprocess.run(cmd, input=user, capture_output=True, text=True, timeout=TIMEOUT_SECONDS,
                              env=child_env(), cwd=work)
    except subprocess.TimeoutExpired as e:
        raise ClaudeCodeError("Claude Code took too long to answer (over 15 minutes). Please try again.") from e
    except OSError as e:
        raise ClaudeCodeError(f"Couldn't start Claude Code: {e}") from e
    finally:
        Path(system_file).unlink(missing_ok=True)

    try:
        data = json.loads(proc.stdout)
    except ValueError:
        tail = (proc.stderr or proc.stdout or "").strip()[-400:]
        raise ClaudeCodeError(f"Claude Code failed (exit code {proc.returncode}). {tail}") from None
    if data.get("is_error") or data.get("subtype") != "success":
        raise ClaudeCodeError(_error_message(data))
    if data.get("stop_reason") == "refusal":
        raise ClaudeCodeError("Claude declined this request. Try generating a different task.")
    return data
