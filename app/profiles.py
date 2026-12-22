"""Profiles: several people can practise on one computer, each with their own progress and their own
Claude account.

The list of profiles is data/profiles.json. Each profile has its own folder with its database,
recordings and pictures: data/profiles/<id>/, with its own Claude Code login (claude-code/) and
Antigravity login (antigravity/) if it has them. (The first profile of an install from before profiles
keeps its data where it was, in data/ itself.)

Claude and Google accounts: one profile may use this computer's own sign-ins (the `claude` login,
`ant auth login` and the `agy` login). Every other profile signs in with its own accounts: its Claude
Code login is kept in its own folder (CLAUDE_CONFIG_DIR), its API sign-in is the `ant` profile
"celpip-<id>", and its Antigravity login is a file in its own folder (see app/llm/antigravity.py).
So nobody's practice runs on someone else's Claude or Google plan.

Profiles keep practice apart but are not locked: anyone using this computer can open any profile.
"""

import json
import re
import shutil
import threading
import uuid
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

from . import db

REGISTRY_NAME = "profiles.json"
COOKIE = "celpip_profile"
COLORS = ["violet", "teal", "orange", "pink", "blue", "green", "amber", "slate"]
MAX_NAME = 40
# Settings a new profile starts with, copied from the profile that uses this computer's Claude sign-in.
COPIED_SETTINGS = ["claude_backend", "claude_model", "claude_effort_grading", "claude_effort_generation",
                   "claude_effort_light", "claude_fallbacks", "scene_illustrations", "precise_mode", "precise_passes",
                   "apply_length_caps", "whisper_model", "tts_engine", "tts_speed"]
_DIR = re.compile(r"^(\.|profiles/[a-f0-9]{8})$")
_ID = re.compile(r"^[a-f0-9]{8}$")
# The legacy profile (dir ".") shares data/ with other things; these are the only entries that are its own.
_LEGACY_ENTRIES = ["celpip.db", "celpip.db-wal", "celpip.db-shm", "audio", "images", "claude_code",
                   "claude-code", "antigravity"]  # the last two: its own Claude Code and Antigravity logins

_lock = threading.RLock()
_current: ContextVar[dict | None] = ContextVar("celpip_profile", default=None)
_last_active: str | None = None


class ProfileError(ValueError):
    """Message is safe to show in the UI."""


def _registry() -> Path:
    return db.DATA_DIR / REGISTRY_NAME


def _load() -> list[dict]:
    try:
        data = json.loads(_registry().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    out = []
    for p in data.get("profiles", []):
        if isinstance(p, dict) and _ID.match(str(p.get("id", ""))) and _DIR.match(str(p.get("dir", ""))):
            out.append(p)
    return out


def _save(profiles: list[dict]) -> None:
    path = _registry()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"profiles": profiles}, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def all_profiles() -> list[dict]:
    with _lock:
        return _load()


def get(profile_id: str | None) -> dict | None:
    if not profile_id or not _ID.match(profile_id):
        return None
    return next((p for p in all_profiles() if p["id"] == profile_id), None)


def folder(profile: dict) -> Path:
    return (db.DATA_DIR / profile["dir"]).resolve()


# ---------------- the profile being served ----------------

@contextmanager
def use(profile: dict):
    """Run the block as this profile: its database, files, settings and Claude account."""
    token = _current.set(profile)
    try:
        with db.using(folder(profile)):
            yield
    finally:
        _current.reset(token)


def current() -> dict | None:
    return _current.get()


def mark_active(profile_id: str) -> None:
    global _last_active
    _last_active = profile_id


def last_active() -> dict | None:
    """The profile that used the app most recently: background preparation works for it."""
    return get(_last_active)


def claude_config_dir(profile: dict | None = None) -> Path | None:
    """Where this profile's own Claude Code login is kept. None means this computer's usual login."""
    profile = profile or current()
    if not profile or profile.get("computer_login"):
        return None
    return folder(profile) / "claude-code"


def ant_profile(profile: dict | None = None) -> str | None:
    """The `ant auth login` profile for this profile's own API sign-in. None means this computer's usual one."""
    profile = profile or current()
    if not profile or profile.get("computer_login"):
        return None
    return f"celpip-{profile['id']}"


# ---------------- managing profiles ----------------

def _clean_name(name: str, profiles: list[dict], skip_id: str | None = None) -> str:
    name = re.sub(r"\s+", " ", str(name or "")).strip()
    if not name:
        raise ProfileError("Type a name for the profile.")
    if len(name) > MAX_NAME:
        raise ProfileError(f"Use {MAX_NAME} characters or fewer.")
    if any(p["name"].casefold() == name.casefold() and p["id"] != skip_id for p in profiles):
        raise ProfileError(f"There's already a profile called {name}.")
    return name


def migrate_legacy() -> None:
    """An install from before profiles: its data becomes the first profile, using this computer's Claude sign-in."""
    with _lock:
        if _registry().exists() or not (db.DATA_DIR / "celpip.db").exists():
            return
        _save([{"id": uuid.uuid4().hex[:8], "name": "My profile", "dir": ".", "color": COLORS[0],
                "computer_login": True, "created_at": db.now()}])


def init_all() -> None:
    for p in all_profiles():
        db.init_db(folder(p))


def computer_login_taken() -> bool:
    return any(p.get("computer_login") for p in all_profiles())


def _own_antigravity_supported() -> bool:
    from .llm import antigravity

    return antigravity.OWN_LOGIN_SUPPORTED


def create(name: str, computer_login: bool = False) -> dict:
    """computer_login: this profile uses the Claude sign-ins already set up on this computer. Only for the
    person they belong to, and only one profile can have it."""
    from . import config

    with _lock:
        profiles = _load()
        name = _clean_name(name, profiles)
        if computer_login and any(p.get("computer_login") for p in profiles):
            raise ProfileError("Another profile already uses this computer's Claude sign-in.")
        computer = bool(computer_login)
        pid = uuid.uuid4().hex[:8]
        used = {p.get("color") for p in profiles}
        color = next((c for c in COLORS if c not in used), COLORS[len(profiles) % len(COLORS)])
        profile = {"id": pid, "name": name, "dir": f"profiles/{pid}", "color": color,
                   "computer_login": computer, "created_at": db.now()}
        template = next((p for p in profiles if p.get("computer_login")), profiles[0] if profiles else None)
        start = {}
        if template:
            with use(template):
                start = {k: config.get(k) for k in COPIED_SETTINGS}
        if not computer:
            start["claude_auth"] = "signin"  # its own sign-in only, never someone else's API key by default
            if start.get("claude_backend") == "antigravity" and not _own_antigravity_supported():
                start["claude_backend"] = "claude_code"  # here agy has one Google sign-in per computer account
        db.init_db(folder(profile))
        with use(profile):
            config.update(start)
        profiles.append(profile)
        _save(profiles)
        return profile


def update(profile_id: str, name: str | None = None, color: str | None = None,
           computer_login: bool | None = None) -> dict:
    """Edit a profile's name, colour, or whether it uses this computer's Claude sign-in.

    computer_login=True moves this computer's sign-in to this profile from the profile that had it (for
    when the person it belongs to uses another profile). A profile that loses it switches to "sign-in
    only", so it never falls back to an API key in .env that belongs to someone else.
    """
    from . import config

    with _lock:
        profiles = _load()
        profile = next((p for p in profiles if p["id"] == profile_id), None)
        if not profile:
            raise KeyError(profile_id)
        if name is not None:
            profile["name"] = _clean_name(name, profiles, skip_id=profile_id)
        if color is not None:
            if color not in COLORS:
                raise ProfileError("Choose one of the colours shown.")
            profile["color"] = color
        losing = []
        if computer_login is True and not profile.get("computer_login"):
            losing = [p for p in profiles if p.get("computer_login")]
            profile["computer_login"] = True
        elif computer_login is False and profile.get("computer_login"):
            losing = [profile]
        for p in losing:
            p["computer_login"] = False
        _save(profiles)
        for p in losing:
            try:
                with use(p):
                    changes = {"claude_auth": "signin"}
                    if config.get("claude_backend") == "antigravity" and not _own_antigravity_supported():
                        changes["claude_backend"] = "claude_code"  # here agy has one Google sign-in per computer account
                    config.update(changes)
            except Exception:  # noqa: BLE001 - a damaged profile; it can't use any key anyway
                pass
        return profile


def delete(profile_id: str) -> None:
    """Remove the profile and everything in its folder: progress, recordings and its own Claude Code and
    Antigravity logins."""
    global _last_active
    with _lock:
        profiles = _load()
        profile = next((p for p in profiles if p["id"] == profile_id), None)
        if not profile:
            raise KeyError(profile_id)
        _save([p for p in profiles if p["id"] != profile_id])
        if _last_active == profile_id:
            _last_active = None
    home = folder(profile)
    if profile["dir"] == ".":
        for entry in _LEGACY_ENTRIES:
            target = home / entry
            if target.is_dir():
                shutil.rmtree(target, ignore_errors=True)
            else:
                target.unlink(missing_ok=True)
    elif home.parent == (db.DATA_DIR / "profiles").resolve():
        shutil.rmtree(home, ignore_errors=True)


def summary(profile: dict) -> dict:
    """What the profile picker shows. No Claude account details."""
    out = {k: profile.get(k) for k in ("id", "name", "color", "computer_login", "created_at")}
    try:
        with use(profile):
            row = db.query_one("SELECT COUNT(*) n, MAX(created_at) last FROM attempts WHERE status != 'failed'")
            out.update(attempts=row["n"], last_practice=row["last"], test_date=db.get_setting("plan_test_date"))
    except Exception:  # noqa: BLE001 - a damaged profile still shows in the list, so it can be deleted
        out.update(attempts=0, last_practice=None, test_date=None)
    return out

