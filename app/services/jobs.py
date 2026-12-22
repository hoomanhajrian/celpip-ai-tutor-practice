"""Tiny background-job runner: a thread per job, progress stored in SQLite, polled by the UI."""

import contextvars
import logging
import threading
import traceback
import uuid
from typing import Callable

from .. import db
from ..llm.claude import LLMError

log = logging.getLogger("celpip.jobs")


class Job:
    def __init__(self, job_id: str):
        self.id = job_id

    def progress(self, fraction: float, message: str) -> None:
        db.execute(
            "UPDATE jobs SET progress=?, message=?, updated_at=? WHERE id=?",
            (max(0.0, min(1.0, fraction)), message, db.now(), self.id),
        )


def start(kind: str, fn: Callable[..., dict], *args) -> str:
    job_id = uuid.uuid4().hex[:12]
    ts = db.now()
    db.execute(
        "INSERT INTO jobs(id, kind, status, progress, message, created_at, updated_at) VALUES(?,?,?,?,?,?,?)",
        (job_id, kind, "running", 0.0, "Starting…", ts, ts),
    )

    def run():
        job = Job(job_id)
        try:
            result = fn(job, *args) or {}
            db.execute(
                "UPDATE jobs SET status='done', progress=1, message='Done', result=?, updated_at=? WHERE id=?",
                (db.dumps(result), db.now(), job_id),
            )
        except LLMError as e:
            db.execute("UPDATE jobs SET status='failed', error=?, updated_at=? WHERE id=?", (str(e), db.now(), job_id))
        except Exception as e:  # noqa: BLE001 - report anything to the UI rather than dying silently
            log.error("Job %s failed: %s", job_id, traceback.format_exc())
            db.execute(
                "UPDATE jobs SET status='failed', error=?, updated_at=? WHERE id=?",
                (f"{type(e).__name__}: {e}", db.now(), job_id),
            )

    # The job runs for the profile that started it (its database, files and Claude account).
    context = contextvars.copy_context()
    threading.Thread(target=context.run, args=(run,), name=f"job-{kind}-{job_id}", daemon=True).start()
    return job_id


def get(job_id: str) -> dict | None:
    row = db.query_one("SELECT * FROM jobs WHERE id=?", (job_id,))
    if row and isinstance(row.get("result"), str):
        import json
        try:
            row["result"] = json.loads(row["result"])
        except json.JSONDecodeError:
            pass
    return row
