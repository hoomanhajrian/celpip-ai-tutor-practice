"""Which Claude credential the app uses.

Preferred: the browser sign-in from the Anthropic CLI (`ant auth login`). The CLI stores it under
~/.config/anthropic (outside this project), access tokens are short-lived and refresh themselves,
and `ant auth logout` revokes it. Fallback: an ANTHROPIC_API_KEY in .env.

This module only checks whether the sign-in profile's *config* file exists. It never opens the
credentials file: the Anthropic SDK reads that itself when it sends a request.

App profiles: the profile that uses this computer's sign-in uses `ant`'s active profile as usual.
Every other app profile has its own `ant` profile, "celpip-<id>", signed in with
`ant --profile celpip-<id> auth login`.
"""

import os
import re
import sys
from pathlib import Path

from .. import config, profiles

# Setting "claude_auth":
#   auto    - use the sign-in if there is one, otherwise the API key in .env (default)
#   signin  - only the sign-in; an API key in .env is ignored
#   api_key - only the API key in .env
MODES = ("auto", "signin", "api_key")

_PROFILE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


def config_dir() -> Path:
    """Where `ant auth login` keeps its files (same rule as the SDK)."""
    env = os.environ.get("ANTHROPIC_CONFIG_DIR")
    if env:
        return Path(env)
    if sys.platform == "win32":
        appdata = os.environ.get("APPDATA")
        return (Path(appdata) if appdata else Path.home() / "AppData" / "Roaming") / "Anthropic"
    return Path.home() / ".config" / "anthropic"


def active_profile() -> str | None:
    """The app profile's own `ant` profile; else ANTHROPIC_PROFILE, else the CLI's active_config pointer,
    else "default". None if the name is unsafe."""
    own = profiles.ant_profile()
    if own:
        return own
    name = os.environ.get("ANTHROPIC_PROFILE", "").strip()
    if not name:
        try:
            name = (config_dir() / "active_config").read_text(encoding="utf-8").strip()
        except OSError:
            name = ""
    name = name or "default"
    return name if _PROFILE_NAME.match(name) and ".." not in name else None


def signed_in(profile: str | None) -> bool:
    if not profile:
        return False
    try:
        return (config_dir() / "configs" / f"{profile}.json").is_file()
    except OSError:
        return False


def api_key() -> str | None:
    return os.getenv("ANTHROPIC_API_KEY") or None


def mode() -> str:
    value = str(config.get("claude_auth") or "auto")
    return value if value in MODES else "auto"


def resolve() -> dict:
    """Decide which credential to use. Cheap (two stat calls), so it runs before every request:
    signing in or out takes effect without restarting the app."""
    m = mode()
    profile = active_profile()
    has_signin = signed_in(profile)
    key = api_key()
    if m in ("auto", "signin") and has_signin:
        method = "signin"
    elif m in ("auto", "api_key") and key:
        method = "api_key"
    elif m == "auto" and os.getenv("ANTHROPIC_AUTH_TOKEN"):
        method = "auth_token"  # a bearer token set up outside this app
    else:
        method = "none"
    return {
        "mode": m,
        "method": method,
        "profile": profile if has_signin else None,
        "signed_in": has_signin,
        "key_in_env": bool(key),
    }


def login_command() -> str:
    own = profiles.ant_profile()
    return f"ant --profile {own} auth login" if own else "ant auth login"


def missing_message(info: dict) -> str:
    if info["mode"] == "api_key":
        return ("No ANTHROPIC_API_KEY found. Add it to the .env file and restart the app, "
                f"or switch Settings → Claude sign-in to use `{login_command()}` instead.")
    if info["mode"] == "signin":
        return (f"Not signed in to Claude. In a terminal, run `{login_command()}`, approve in the browser, "
                "then try again (no restart needed).")
    return (f"Claude isn't connected. In a terminal, run `{login_command()}` and approve in the browser "
            "(recommended, no restart needed), or add ANTHROPIC_API_KEY to the .env file and restart the app.")
