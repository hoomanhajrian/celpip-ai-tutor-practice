"""Practice tasks: generate (background job), list, fetch, delete."""

import shutil

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import db
from ..services import generation, jobs
from ..specs import SECTION_KINDS, section_of, spec_for

router = APIRouter(prefix="/api/tasks")


class GenerateIn(BaseModel):
    kind: str | None = None  # a specific task type, e.g. "r2"
    section: str | None = None  # or a whole section: the type you've had least of is picked


@router.post("/generate")
def generate(body: GenerateIn):
    if body.kind:
        try:
            section_of(body.kind)
        except KeyError:
            raise HTTPException(400, f"Unknown task kind '{body.kind}'") from None
        kind = body.kind
    elif body.section:
        if body.section not in SECTION_KINDS:
            raise HTTPException(400, f"Unknown section '{body.section}'")
        kind = generation.least_practised_kind(body.section)
    else:
        raise HTTPException(400, "Say which task kind or section to generate.")
    task_id = generation.create_placeholder(kind)
    job_id = jobs.start(f"generate-{kind}", generation.run_generation, kind, task_id)
    return {"task_id": task_id, "job_id": job_id, "kind": kind, "section": section_of(kind),
            "name": spec_for(kind)["name"]}


@router.get("")
def list_tasks(section: str):
    if section not in SECTION_KINDS:
        raise HTTPException(400, "Unknown section")
    rows = db.query(
        "SELECT t.id, t.kind, t.title, t.status, t.error, t.created_at, "
        "(SELECT COUNT(*) FROM attempts a WHERE a.task_id=t.id) attempts, "
        "(SELECT MAX(overall) FROM attempts a WHERE a.task_id=t.id AND a.status='graded') best "
        "FROM tasks t WHERE t.section=? ORDER BY t.id DESC LIMIT 200",
        (section,),
    )
    return rows


@router.get("/{task_id}")
def get_task(task_id: int):
    task = db.query_one("SELECT * FROM tasks WHERE id=?", (task_id,))
    if not task:
        raise HTTPException(404, "Task not found")
    return task


@router.delete("/{task_id}")
def delete_task(task_id: int):
    task = db.query_one("SELECT * FROM tasks WHERE id=?", (task_id,))
    if not task:
        raise HTTPException(404, "Task not found")
    if task["status"] == "generating":
        raise HTTPException(409, "This task is still being generated.")
    db.execute("DELETE FROM tasks WHERE id=?", (task_id,))
    img = (task.get("payload") or {}).get("image") if isinstance(task.get("payload"), dict) else None
    if img:
        (db.image_dir() / img).unlink(missing_ok=True)
    shutil.rmtree(db.audio_dir() / "listening" / f"task_{task_id}", ignore_errors=True)
    return {"ok": True}
