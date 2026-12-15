"""CELPIP Claude Tutor Practice (celpip-claude-tutor-practice): FastAPI entry point."""

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import db, security
from .routers import attempts, core, guide, plan, progress, tasks
from .services import plan as plan_service

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("celpip")

db.init_db()


@asynccontextmanager
async def lifespan(_app):
    # Prepares the 30-day plan's practice tasks in the background while the app runs
    # (only when "Prepare practice in the background" is on).
    if not os.getenv("CELPIP_DISABLE_FILLER"):
        plan_service.start_filler()
    yield


app = FastAPI(title="CELPIP Claude Tutor Practice", lifespan=lifespan)
for r in (core.router, tasks.router, attempts.router, progress.router, plan.router, guide.router):
    app.include_router(r)

STATIC_DIR = db.BASE_DIR / "static"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
app.mount("/media/audio", StaticFiles(directory=db.AUDIO_DIR), name="audio")
app.mount("/media/images", StaticFiles(directory=db.IMAGE_DIR), name="images")


@app.middleware("http")
async def private_and_secure(request, call_next):
    # Only this computer's browser, on the app's own pages, may use the app (see app/security.py).
    reason = security.blocked_reason(request.method, request.url.path,
                                     request.client.host if request.client else None, request.headers)
    if reason:
        log.warning("Blocked %s %s from %s: %s", request.method, request.url.path,
                    request.client.host if request.client else "?", reason)
        response = JSONResponse({"detail": reason}, status_code=403)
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
