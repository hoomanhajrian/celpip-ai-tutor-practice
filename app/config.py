"""Runtime configuration: secrets from .env, tunables from the settings table (editable in the UI)."""

import os
import re

from dotenv import load_dotenv

from . import db

load_dotenv(db.BASE_DIR / ".env")

DEFAULTS = {
    # Claude
    # Backend: "api" = Claude API (Console credits / API key); "claude_code" = the official `claude`
    # CLI signed in with the user's own claude.ai subscription (personal use only).
    # "antigravity" = Gemini through the official Google Antigravity CLI (`agy`), signed in with the user's
    # own Google account; only for the profile that uses this computer's own sign-ins (app/llm/antigravity.py).
    # A new install's choice (install.sh writes CELPIP_DEFAULT_BACKEND to .env); each profile can change it.
    "claude_backend": os.getenv("CELPIP_DEFAULT_BACKEND", "api")
    if os.getenv("CELPIP_DEFAULT_BACKEND") in ("api", "claude_code", "antigravity") else "api",
    # Credentials: "auto" = `ant auth login` sign-in if present, else ANTHROPIC_API_KEY;
    # "signin" = sign-in only; "api_key" = API key only. See app/llm/auth.py.
    "claude_auth": "auto",
    "claude_model": "claude-opus-5-5",
    "claude_effort_grading": "high",
    "claude_effort_generation": "medium",
    "claude_effort_light": "low",
    "claude_fallbacks": True,
    # Antigravity model slug from `agy models`; "" = the account's default model
    "agy_model": "",
    # Speaking pictures (Tasks 3, 4, 8): Claude draws an SVG illustration of the scene
    "scene_illustrations": True,
    # 30-day plan: prepare the plan's practice tasks in the background (uses Claude; see app/services/plan.py)
    "bank_autofill": False,
    # Grading
    "precise_mode": False,
    "precise_passes": 3,
    "apply_length_caps": True,
    "target_level": 9,
    # Local models
    "whisper_model": "small.en",
    "tts_engine": "kokoro",  # "kokoro" or "browser"
    "tts_speed": 1.0,
}

EFFORT_LEVELS = ["low", "medium", "high", "xhigh", "max"]


def get(key: str):
    return db.get_setting(key, DEFAULTS.get(key))


def all_settings() -> dict:
    out = dict(DEFAULTS)
    for row in db.query("SELECT key, value FROM settings"):
        key = row["key"]
        if key in DEFAULTS:
            out[key] = db.get_setting(key)
    return out


def update(values: dict) -> dict:
    for key, value in values.items():
        if key not in DEFAULTS:
            continue
        default = DEFAULTS[key]
        if key == "claude_auth" and value not in ("auto", "signin", "api_key"):
            continue
        if key == "claude_backend" and value not in ("api", "claude_code", "antigravity"):
            continue
        if key == "agy_model" and not re.fullmatch(r"([A-Za-z0-9][A-Za-z0-9 ._()\-]{0,79})?", str(value).strip()):
            continue  # a model slug or display name from `agy models`, never something that looks like a flag
        if isinstance(default, bool):
            value = bool(value)
        elif isinstance(default, int) and not isinstance(default, bool):
            value = int(value)
        elif isinstance(default, float):
            value = float(value)
        else:
            value = str(value).strip()
        db.set_setting(key, value)
    return all_settings()


HOST = "127.0.0.1"  # always: the app has no login, so it only listens on this computer
PORT = int(os.getenv("CELPIP_PORT", "8000"))
