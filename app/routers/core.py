"""Health, settings, specs, usage/cost, jobs and calibration samples."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import config, db, profiles
from ..llm import antigravity, auth, claude, claude_code
from ..services import jobs, models_setup, signin, speech, tts
from ..specs import SECTION_KINDS, public_specs, section_of

router = APIRouter(prefix="/api")


@router.get("/ping")
def ping():
    """Is the app running? Needs no profile: the desktop launcher calls it before anyone has chosen one."""
    return {"app": "celpip-ai-tutor-practice", "ok": True}


@router.get("/health")
def health():
    claude_auth = auth.resolve()
    backend = claude.backend()
    cc = claude_code.status() if backend == "claude_code" else None
    ag = antigravity.status() if backend == "antigravity" else None
    profile = profiles.current() or {}
    owner = next((p for p in profiles.all_profiles() if p.get("computer_login")), None)
    return {
        "profile": {"id": profile.get("id"), "name": profile.get("name"), "computer_login": bool(profile.get("computer_login"))},
        # The profile that uses this computer's own sign-ins, if it isn't this one (to offer moving them here),
        # or that no profile uses them (that profile was deleted).
        "computer_profile": owner["name"] if owner and owner["id"] != profile.get("id") else None,
        "computer_login_free": owner is None,
        "claude_backend": backend,
        # Which API credential would be used. Never includes the key or token itself.
        "claude_auth": claude_auth,
        "ant_login_command": auth.login_command(),
        # Claude Code CLI state (version, signed in, plan type). No email or token.
        "claude_code": cc,
        # Antigravity CLI state (installed, signed in). No account details.
        "antigravity": ag,
        "antigravity_allowed": antigravity.allowed(),
        "claude_ready": ag["ready"] if ag else cc["ready"] if cc else claude_auth["method"] != "none",
        "claude_model": config.get("claude_model"),
        "whisper_model": config.get("whisper_model"),
        "whisper_ready": speech.model_downloaded(),
        "kokoro_ready": tts.available(),
    }


@router.post("/setup/models")
def download_models():
    """Download the speech models (Whisper and Kokoro, about 580 MB) in the background."""
    return {"job_id": jobs.start("download-models", models_setup.run_job)}


def _signin(fn, kind: str):
    if kind not in signin.KINDS:
        raise HTTPException(404, "Unknown sign-in.")
    try:
        return fn(kind)
    except signin.SignInError as e:
        raise HTTPException(400, str(e)) from e


@router.post("/signin/{kind}")
def signin_start(kind: str):
    """Start the CLI's own browser sign-in for this profile (Claude Code or Antigravity)."""
    return _signin(signin.start, kind)


@router.get("/signin/{kind}")
def signin_state(kind: str):
    return _signin(signin.state, kind)


@router.delete("/signin/{kind}")
def signin_cancel(kind: str):
    return _signin(signin.cancel, kind)


@router.post("/signin/{kind}/signout")
def signin_signout(kind: str):
    """Sign this profile's own login out (never the computer's own sign-in)."""
    return _signin(signin.sign_out, kind)


@router.get("/specs")
def specs():
    return public_specs()


@router.get("/settings")
def get_settings():
    return {"settings": config.all_settings(), "effort_levels": config.EFFORT_LEVELS}


@router.put("/settings")
def put_settings(values: dict):
    return {"settings": config.update(values), "effort_levels": config.EFFORT_LEVELS}


@router.get("/models")
def models():
    try:
        if claude.backend() == "antigravity":
            found = antigravity.models()
            return {"models": [m["id"] for m in found], "names": {m["id"]: m["name"] for m in found}, "backend": "antigravity"}
        return {"models": [m for m in claude.list_models() if m.startswith("claude")], "backend": claude.backend()}
    except antigravity.AntigravityError as e:
        raise HTTPException(502, str(e)) from e
    except claude.LLMError as e:
        raise HTTPException(502, str(e)) from e


@router.get("/usage")
def usage():
    def totals(where: str = "", params=()):
        row = db.query_one(
            "SELECT COUNT(*) calls, COALESCE(SUM(input_tokens),0) input_tokens, COALESCE(SUM(output_tokens),0) output_tokens, "
            "COALESCE(SUM(cache_read_tokens),0) cache_read_tokens, COALESCE(SUM(cost_usd),0) cost_usd, "
            "COALESCE(SUM(provider IN ('claude_code', 'antigravity')),0) subscription_calls FROM usage " + where,
            params,
        )
        row["cost_usd"] = round(row["cost_usd"], 4)
        return row

    by_purpose = db.query(
        "SELECT purpose, COUNT(*) calls, ROUND(COALESCE(SUM(cost_usd),0), 4) cost_usd FROM usage GROUP BY purpose ORDER BY cost_usd DESC"
    )
    return {
        "today": totals("WHERE substr(created_at,1,10)=substr(?,1,10)", (db.now(),)),
        "all_time": totals(),
        "by_purpose": by_purpose,
    }


@router.get("/jobs/{job_id}")
def job(job_id: str):
    row = jobs.get(job_id)
    if not row:
        raise HTTPException(404, "Job not found")
    return row


class CalibrationIn(BaseModel):
    kind: str
    prompt: str
    response: str
    official: dict
    notes: str = ""


@router.get("/calibration")
def list_calibration():
    return db.query("SELECT * FROM calibration_samples ORDER BY id DESC")


@router.post("/calibration")
def add_calibration(sample: CalibrationIn):
    if sample.kind not in SECTION_KINDS["writing"] and sample.kind not in SECTION_KINDS["speaking"]:
        raise HTTPException(400, "Calibration samples are for Writing or Speaking tasks.")
    if not sample.official.get("overall"):
        raise HTTPException(400, "The official overall level is required.")
    sid = db.execute(
        "INSERT INTO calibration_samples(section, kind, prompt, response, official, notes, created_at) VALUES(?,?,?,?,?,?,?)",
        (section_of(sample.kind), sample.kind, sample.prompt, sample.response, db.dumps(sample.official), sample.notes, db.now()),
    )
    return {"id": sid}


@router.delete("/calibration/{sample_id}")
def delete_calibration(sample_id: int):
    db.execute("DELETE FROM calibration_samples WHERE id=?", (sample_id,))
    return {"ok": True}
