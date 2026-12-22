"""Gemini through Google Antigravity: runs the official Antigravity CLI (`agy`) in headless mode
(`agy -p`), signed in with the user's own Google account (Free, Google AI Plus, Pro or Ultra). No
Google API key and no billing account.

Google's Antigravity terms allow running the unmodified CLI in headless mode, including calling it from
another program. They don't allow using its sign-in tokens in other software, or sharing one person's
plan between several people. So the app only runs `agy` and never touches its login, and each person
uses their own Google account:

- The profile that uses this computer's own sign-ins runs `agy` as usual (its login is in the system
  keyring).
- Every other profile runs it with HOME set to a folder of its own and the system keyring out of reach
  (DBUS_SESSION_BUS_ADDRESS points nowhere). agy then keeps that profile's login in a file in its folder
  ("falling back to file"), so each profile signs in with its own Google account. Linux only: on macOS
  and Windows agy always uses the system keychain, so there only the computer's profile can use it.
- The app refuses a profile whose Google account is the same as another profile's. The account is
  compared in memory only; it is never stored or shown.

What Google does with what is sent: under the Antigravity terms, Google uses "Interactions" (prompts
and answers) to improve its products and models, and people at Google may review them, unless the user
turns that off in Antigravity's settings. The Settings page says so before anyone chooses this backend.

Each call sends one prompt on stdin (stream-json), constrains the answer with --json-schema, and runs
from an empty working folder of its own with every tool denied: no shell commands, file reads or
writes, web access or MCP tools. Slash commands are off. API-key and Google Cloud variables are
removed from the environment, so calls always use the signed-in Google plan. Afterwards the call's
conversation is deleted from agy's local history, with its folder of files.

Pictures for Speaking Tasks 3, 4 and 8 (make_image): the same, except that the image tool may run. It saves its
picture in agy's own folder for the conversation (~/.gemini/antigravity-cli/brain/<conversation>/), which
the app reads, copies into the profile's images and then removes.
"""

import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

from .. import profiles

INSTALL_COMMAND = "curl -fsSL https://antigravity.google/cli/install.sh | bash"
TIMEOUT_SECONDS = 15 * 60
# Separate Google logins per profile need agy's file store, which it uses when the keyring is out of reach.
OWN_LOGIN_SUPPORTED = sys.platform.startswith("linux")
# Per-run settings, never saved: deny every tool, and trust only the app's own empty working folder.
DENY_ALL = ["read_file(*)", "write_file(*)", "read_url(*)", "execute_url(*)", "command(*)", "mcp(*)"]
# Removed from the CLI's environment: these would switch it from the Google sign-in to an API key or a
# Google Cloud project.
_ENV_DROP = ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GOOGLE_GEMINI_BASE_URL", "AGY_ADC_AUTH")
# For a profile's own login: config folders must follow its HOME, not the computer user's.
_OWN_ENV_DROP = ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME")
_FRAME = ("You are used as a text-only assistant by a CELPIP practice app. Do not use any tools, files, "
          "commands or web pages: answer only from the instructions and text below.\n\n")
_SIGNED_IN_AS = re.compile(r"signed in as\s+([^\s()<>]+@[^\s()<>]+)", re.I)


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


_CURRENT = object()  # "the profile being served"


def own_home(profile=_CURRENT) -> Path | None:
    """The folder that holds a profile's own agy login, or None for the computer's own sign-in."""
    p = profiles.current() if profile is _CURRENT else profile
    if p is None or p.get("computer_login"):
        return None
    return profiles.folder(p) / "antigravity"


def allowed(profile=_CURRENT) -> bool:
    return OWN_LOGIN_SUPPORTED or own_home(profile) is None


NOT_ALLOWED = ("On this system Antigravity keeps one Google sign-in for the whole computer account, so only the "
               "profile that uses this computer's own sign-ins can use Gemini, and Google doesn't allow sharing one "
               "person's plan. Use Claude with your own Claude account in this profile.")


def work_dir(home: Path | None = None) -> Path:
    """An empty folder outside the project, so no AGENTS.md / GEMINI.md from a repository is picked up.
    One per profile login."""
    base = os.getenv("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    path = Path(base) / "celpip-ai-tutor-practice" / "antigravity" / (home.parent.name if home else "computer")
    path.mkdir(parents=True, exist_ok=True)
    return path


def child_env(home: Path | None = None) -> dict:
    env = {k: v for k, v in os.environ.items() if k not in _ENV_DROP}
    if home is not None:
        home.mkdir(parents=True, exist_ok=True)
        for key in _OWN_ENV_DROP:
            env.pop(key, None)
        env["HOME"] = str(home)
        # No keyring: agy keeps this profile's login in a file under its HOME instead of the computer's keyring.
        env["DBUS_SESSION_BUS_ADDRESS"] = f"unix:path={home / 'no-keyring'}"
    return env


def login_command(home=_CURRENT) -> str:
    """What to type in a terminal to sign this profile in to Antigravity."""
    home = own_home() if home is _CURRENT else home
    if home is None:
        return "agy login"
    return (f"DBUS_SESSION_BUS_ADDRESS={shlex.quote('unix:path=' + str(home / 'no-keyring'))} "
            f"HOME={shlex.quote(str(home))} agy login --no-browser")


def run_settings(home: Path | None = None) -> str:
    return json.dumps({
        "toolPermission": "strict",
        "agentMode": "",
        "permissions": {"deny": DENY_ALL},
        "enableTerminalSandbox": True,
        "allowNonWorkspaceAccess": False,
        "disableSlashCommands": True,
        "trustedWorkspaces": [str(work_dir(home))],
    })


def _base_cmd(home: Path | None) -> list[str]:
    # A profile's own login never attaches to a shared agy server, which could be signed in as someone else.
    return [find_cli()] + (["--no-server"] if home is not None else [])


_status_cache: dict[str, tuple[float, dict, str | None]] = {}  # per login folder: (time, info, account)
_status_lock = threading.RLock()


def status(refresh: bool = False) -> dict:
    """Is agy installed and signed in for this profile? Cached for 60 s per login. Runs `agy --version` and
    `agy login --status`; neither sends a model request."""
    home = own_home()
    if not allowed():
        return {"found": None, "version": None, "logged_in": None, "ready": False, "allowed": False, "own_login": True,
                "problem": NOT_ALLOWED, "install_command": INSTALL_COMMAND, "login_command": login_command(None)}
    info, account = _cached_status(home, refresh)
    if info["ready"] and home is not None and account:
        other = _same_account_as(home, account)
        if other:
            logout = login_command(home).replace(" login --no-browser", " logout")
            info = {**info, "ready": False, "shared_account": True, "problem": (
                f"This profile is signed in to Antigravity with the same Google account as the profile {other}. "
                f"Each person needs their own Google account. In a terminal, run `{logout}`, then "
                f"`{login_command(home)}` and sign in with your own account.")}
    return info


def _cached_status(home: Path | None, refresh: bool = False) -> tuple[dict, str | None]:
    key = str(home or "")
    with _status_lock:
        hit = _status_cache.get(key)
        if not refresh and hit and time.monotonic() - hit[0] < 60:
            return hit[1], hit[2]
        info, account = _check_status(home)
        _status_cache[key] = (time.monotonic(), info, account)
        return info, account


def _same_account_as(home: Path, account: str) -> str | None:
    """The name of another profile signed in to Antigravity with this same Google account, if any."""
    for p in profiles.all_profiles():
        other = own_home(p)
        if other == home:
            continue
        if other is not None and not other.exists():
            continue  # that profile never signed in to Antigravity
        _info, other_account = _cached_status(other)
        if other_account and other_account == account:
            return p["name"]
    return None


def _check_status(home: Path | None) -> tuple[dict, str | None]:
    info = {"found": False, "version": None, "logged_in": False, "ready": False, "allowed": True, "problem": None,
            "own_login": home is not None, "install_command": INSTALL_COMMAND, "login_command": login_command(home)}
    cli = find_cli()
    if not cli:
        info["problem"] = (f"The Antigravity CLI isn't installed (no `agy` command found). In a terminal, run "
                           f"`{INSTALL_COMMAND}`, then `{login_command(home)}`. Or set CELPIP_AGY_CLI in .env to its path.")
        return info, None
    info["found"] = True
    env = child_env(home)
    try:
        out = subprocess.run([cli, "--version"], capture_output=True, text=True, timeout=30, env=env,
                             stdin=subprocess.DEVNULL, cwd=work_dir(home))
        m = re.search(r"\d+\.\d+\.\d+", out.stdout or out.stderr or "")
        info["version"] = m.group(0) if m else None
        login = subprocess.run([cli, "login", "--status"], capture_output=True, text=True, timeout=60, env=env,
                               stdin=subprocess.DEVNULL, cwd=work_dir(home))
    except (OSError, subprocess.SubprocessError) as e:
        info["problem"] = f"Couldn't run the Antigravity CLI: {e}"
        return info, None
    info["logged_in"] = login.returncode == 0
    if not info["logged_in"]:
        info["problem"] = ("The Antigravity CLI isn't signed in" + (" for this profile" if home else "") +
                           f". In a terminal, run `{login_command(home)}` and sign in with your own Google account, "
                           "then press Test connection.")
    info["ready"] = info["problem"] is None
    account = None
    if info["logged_in"]:  # kept in memory only, to spot two profiles on one Google account
        m = _SIGNED_IN_AS.search((login.stdout or "") + " ")
        account = m.group(1).rstrip(".,;").casefold() if m else None
    return info, account


def require_ready() -> dict:
    if not allowed():
        raise AntigravityError(NOT_ALLOWED)
    info = status()
    if not info["ready"]:
        info = status(refresh=True)  # the user may have just fixed it
    if not info["ready"]:
        raise AntigravityError(info["problem"])
    return info


_models_cache: dict[str, tuple[float, list]] = {}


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
    """The models this profile's Google account can use (they depend on the plan)."""
    require_ready()
    home = own_home()
    key = str(home or "")
    hit = _models_cache.get(key)
    if not refresh and hit and time.monotonic() - hit[0] < 600:
        return hit[1]
    try:
        out = subprocess.run(_base_cmd(home) + ["models"], capture_output=True, text=True, timeout=60,
                             env=child_env(home), stdin=subprocess.DEVNULL, cwd=work_dir(home))
    except (OSError, subprocess.SubprocessError) as e:
        raise AntigravityError(f"Couldn't list Antigravity models: {e}") from e
    found = parse_models(out.stdout)
    if out.returncode != 0 or not found:
        raise AntigravityError(_error_message((out.stderr or out.stdout or "no models listed").strip(), home))
    _models_cache[key] = (time.monotonic(), found)
    return found


def auto_model() -> str | None:
    """No model chosen in Settings: the first High-effort model this account offers (else its first model),
    so every result can say exactly which model graded it. None if the list can't be read."""
    try:
        found = models()
    except AntigravityError:
        return None
    high = [m["id"] for m in found if m["id"].endswith("-high")]
    return (high or [m["id"] for m in found] or [None])[0]


def _error_message(text: str, home: Path | None = None) -> str:
    lower = text.lower()
    if re.search(r"authentication required|authentication failed|not signed in|not logged in|unauthenticated|sign in again", lower):
        return (f"The Antigravity CLI isn't signed in. In a terminal, run `{login_command(home)}`, then try again. "
                f"Details: {text[:300]}")
    if re.search(r"quota|rate limit|resource.?exhausted|429|usage limit|limit reached|weekly limit", lower):
        return (f"Your Google plan's Antigravity usage limit has been reached ({text[:200]}). Wait until it "
                "refreshes, or switch to another model or to Claude in Settings.")
    if "invalid model" in lower or "model selection" in lower:
        return "Antigravity doesn't offer the chosen model to this account. Pick another model in Settings."
    if "trust" in lower:
        return (f"Antigravity doesn't trust the app's working folder ({work_dir(home)}). Details: {text[:200]}")
    return f"Antigravity error: {text[:500]}"


_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
IMAGE_TYPES = {b"\xff\xd8\xff": ".jpg", b"\x89PNG\r\n\x1a\n": ".png", b"RIFF": ".webp"}
MAX_IMAGE_BYTES = 15 * 1024 * 1024


def _brain(home: Path | None) -> Path:
    """Where agy keeps each conversation's files, including the pictures its image tool makes."""
    return (home or Path.home()) / ".gemini" / "antigravity-cli" / "brain"


def forget(conversation_id, home: Path | None = None, related=(), since: float | None = None) -> None:
    """Delete the call's conversation from agy's local history (`agy conversations clean`), so a user's
    essays don't pile up there; the app keeps its own copy. `agy conversations clean` leaves the
    conversation's folder of files behind, so the folders of this call's conversations (and of its
    sub-conversations, `related`) are removed too, if they were made during this call (`since`). Best effort.
    (Google's own use of what was sent is governed by its terms and the Enable Telemetry setting, not by this.)"""
    if not conversation_id or not re.fullmatch(r"[A-Za-z0-9_\-]{1,128}", str(conversation_id)):
        return
    try:
        subprocess.run(_base_cmd(home) + ["conversations", "clean", "--yes", str(conversation_id)], capture_output=True,
                       text=True, timeout=60, env=child_env(home), stdin=subprocess.DEVNULL, cwd=work_dir(home))
    except (OSError, subprocess.SubprocessError):
        pass
    brain = _brain(home)
    for cid in {str(conversation_id), *related}:
        folder = brain / cid
        if (_UUID.fullmatch(cid) and folder.is_dir() and folder.parent == brain
                and (since is None or folder.stat().st_mtime >= since - 5)):
            shutil.rmtree(folder, ignore_errors=True)


def _call(prompt: str, settings: str, *, model: str | None, json_schema: dict | None = None) -> tuple[dict, str, float]:
    """One headless agy run for this profile. Returns (result envelope, raw output, start time)."""
    require_ready()
    home = own_home()
    model = model or auto_model()
    cmd = _base_cmd(home) + [
        # Print mode with the prompt on stdin: `-p` takes the prompt as its value, so it is left empty here.
        "--print=",
        "--input-format", "stream-json",
        "--output-format", "stream-json",
        "--settings", settings,
        "--disable-slash-commands",
        "--print-timeout", f"{TIMEOUT_SECONDS // 60}m",
    ]
    if model:
        cmd += ["--model", model]
    if json_schema is not None:
        cmd += ["--json-schema", json.dumps(json_schema)]
    line = json.dumps({"event": "user", "message": {"content": prompt}}) + "\n"
    started = time.time()
    try:
        proc = subprocess.run(cmd, input=line, capture_output=True, text=True, timeout=TIMEOUT_SECONDS + 60,
                              env=child_env(home), cwd=work_dir(home))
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
    if result is None:
        tail = (proc.stderr or proc.stdout or "").strip()[-400:]
        raise AntigravityError(_error_message(tail or f"no answer (exit code {proc.returncode})", home))
    if result.get("status") != "SUCCESS":
        forget(result.get("conversation_id"), home, set(_UUID.findall(proc.stdout or "")), started)
        raise AntigravityError(_error_message(str(result.get("error") or result.get("status") or "unknown error"), home))
    return result, proc.stdout or "", started


def run(system: str, user: str, *, model: str | None, json_schema: dict | None = None) -> dict:
    """One headless call. Returns the CLI's result envelope (with `structured_output` when a schema is given)."""
    home = own_home()
    result, out, started = _call(f"{_FRAME}{system}\n\n----------\n\n{user}", run_settings(home), model=model,
                                 json_schema=json_schema)
    forget(result.get("conversation_id"), home, set(_UUID.findall(out)), started)
    return result


def image_settings(home: Path | None = None) -> str:
    """Like run_settings, but the image tool may run (it saves its picture in agy's own folder, not through
    the file tools). Shell commands, file writes, web access and MCP tools stay denied."""
    return json.dumps({
        "toolPermission": "request-review",
        "agentMode": "",
        "permissions": {"deny": ["write_file(*)", "read_url(*)", "execute_url(*)", "command(*)", "mcp(*)"]},
        "enableTerminalSandbox": True,
        "allowNonWorkspaceAccess": False,
        "disableSlashCommands": True,
        "trustedWorkspaces": [str(work_dir(home))],
    })


IMAGE_PROMPT = (
    "Use your image generation tool exactly once to create one realistic, photo-style picture of the scene below, "
    "in landscape format, for an English speaking test: every person, animal and object in the description must be "
    "clearly visible, and the picture must contain no text or captions. Don't save, copy, convert or open the file "
    "afterwards: the app collects it by itself. When the picture is made, reply with just DONE.\n\nScene: ")


def _image_kind(data: bytes) -> str | None:
    for magic, suffix in IMAGE_TYPES.items():
        if data.startswith(magic) and (suffix != ".webp" or data[8:12] == b"WEBP"):
            return suffix
    return None


def make_image(description: str, *, model: str | None = None) -> tuple[bytes, str, dict]:
    """A picture of the scene from Gemini's image tool (through agy). Returns (image bytes, file suffix, result)."""
    home = own_home()
    result, out, started = _call(IMAGE_PROMPT + description.strip(), image_settings(home), model=model)
    ids = {str(result.get("conversation_id") or ""), *_UUID.findall(out)}
    brain = _brain(home)
    found = []
    for cid in ids:
        folder = brain / cid
        if _UUID.fullmatch(cid) and folder.is_dir():
            found += [f for f in folder.iterdir() if f.is_file() and f.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp")
                      and f.stat().st_mtime >= started - 5]
    data, suffix = None, None
    for f in sorted(found, key=lambda f: f.stat().st_mtime, reverse=True):  # the last picture it made
        if f.stat().st_size <= MAX_IMAGE_BYTES:
            candidate = f.read_bytes()
            suffix = _image_kind(candidate)
            if suffix:
                data = candidate
                break
    forget(result.get("conversation_id"), home, ids - {""}, started)
    if data is None:
        raise AntigravityError("Gemini didn't make a picture this time (the scene is described in words instead).")
    return data, suffix, result
