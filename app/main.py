"""CELPIP AI Tutor Practice (celpip-ai-tutor-practice): FastAPI entry point."""

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import db, profiles, security
from .routers import attempts, core, guide, plan, progress, spelling, tasks
from .routers import profiles as profiles_router
from .services import plan as plan_service

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("celpip")

# Each profile has its own database; an install from before profiles becomes the first profile.
profiles.migrate_legacy()
profiles.init_all()


@asynccontextmanager
async def lifespan(_app):
    # Prepares the study plan's next tests in the background while the app runs, for the profile
    # that used the app last (only when its "Keep the next tests ready" is on).
    if not os.getenv("CELPIP_DISABLE_FILLER"):
        plan_service.start_filler()
    yield


app = FastAPI(title="CELPIP AI Tutor Practice", lifespan=lifespan)
for r in (profiles_router.router, core.router, tasks.router, attempts.router, progress.router, plan.router, guide.router,
          spelling.router):
    app.include_router(r)

STATIC_DIR = db.BASE_DIR / "static"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


PUBLIC_API = ("/api/profiles", "/api/ping")  # usable before a profile is chosen


def _needs_profile(path: str) -> bool:
    if path.startswith("/media/"):
        return True
    return path.startswith("/api/") and not any(path == p or path.startswith(p + "/") for p in PUBLIC_API)


@app.get("/media/{kind}/{path:path}")
def media(kind: str, path: str):
    """The current profile's recordings, Listening audio and pictures."""
    base = {"audio": db.audio_dir, "images": db.image_dir}.get(kind)
    if base is None:
        raise HTTPException(404)
    root = base().resolve()
    target = (root / path).resolve()
    if not target.is_relative_to(root) or not target.is_file():
        raise HTTPException(404)
    return FileResponse(target)


@app.middleware("http")
async def private_and_secure(request, call_next):
    # Only this computer's browser, on the app's own pages, may use the app (see app/security.py).
    reason = security.blocked_reason(request.method, request.url.path,
                                     request.client.host if request.client else None, request.headers)
    if reason:
        log.warning("Blocked %s %s from %s: %s", request.method, request.url.path,
                    request.client.host if request.client else "?", reason)
        response = JSONResponse({"detail": reason}, status_code=403)
    elif _needs_profile(request.url.path):
        profile = profiles.get(request.cookies.get(profiles.COOKIE))
        sent = request.headers.get("x-celpip-profile")
        if not profile:
            response = JSONResponse({"detail": "Choose who is practising first.", "code": "no_profile"}, status_code=401)
        elif sent and sent != profile["id"]:
            # This tab was opened as another profile; never let it write into the new one's data.
            response = JSONResponse({"detail": "The profile was switched in another tab. Reload this page to "
                                     "continue as the current profile.", "code": "profile_changed"}, status_code=409)
        else:
            profiles.mark_active(profile["id"])
            with profiles.use(profile):
                response = await call_next(request)
    else:
        response = await call_next(request)
    if request.url.path.startswith("/media/images/"):
        # Generated SVG pictures: never allow scripts; inline styles are fine.
        response.headers["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'; img-src data:"
    else:
        # Everything is served locally; no third-party scripts, styles or fonts.
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; "
            "style-src 'self'; script-src 'self'; connect-src 'self'"
        )
    response.headers["X-Content-Type-Options"] = "nosniff"
    if request.url.path == "/" or request.url.path.startswith("/static/"):
        # Always revalidate the app's own code (cheap on localhost, via ETag), so after an update
        # the browser never mixes old and new JavaScript modules.
        response.headers["Cache-Control"] = "no-cache"
    return response


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")
