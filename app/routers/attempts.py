"""Submitting answers and reading results."""

import json

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from .. import db
from ..services import grading, jobs, scoring
from ..specs import SECTION_KINDS

router = APIRouter(prefix="/api")

MAX_AUDIO_BYTES = 25 * 1024 * 1024
AUDIO_TYPES = {"audio/webm": "webm", "audio/ogg": "ogg", "audio/mp4": "m4a", "audio/mpeg": "mp3", "audio/wav": "wav", "audio/x-wav": "wav"}


def _ready_task(task_id: int, section: str) -> dict:
    task = db.query_one("SELECT * FROM tasks WHERE id=?", (task_id,))
    if not task or task["section"] != section:
        raise HTTPException(404, "Task not found")
    if task["status"] != "ready":
        raise HTTPException(409, "This task isn't ready yet.")
    return task


class WritingIn(BaseModel):
    task_id: int
    text: str
    seconds_used: int = 0


@router.post("/writing/submit")
def submit_writing(body: WritingIn):
    task = _ready_task(body.task_id, "writing")
    text = body.text.strip()
    if not text:
        raise HTTPException(400, "Write something first.")
    facts = grading.writing_facts(task, text, body.seconds_used)
    attempt_id = db.execute(
        "INSERT INTO attempts(task_id, section, kind, response, facts, status, created_at) VALUES(?,?,?,?,?,?,?)",
        (task["id"], "writing", task["kind"], text, db.dumps(facts), "pending", db.now()),
    )
    job_id = jobs.start("grade-writing", grading.grade_writing, attempt_id)
    return {"attempt_id": attempt_id, "job_id": job_id}


@router.post("/speaking/submit")
async def submit_speaking(task_id: int = Form(...), audio: UploadFile = File(...), choice: str = Form("")):
    task = _ready_task(task_id, "speaking")
    content_type = (audio.content_type or "audio/webm").split(";")[0].strip()
    ext = AUDIO_TYPES.get(content_type, "webm")
    data = await audio.read()
    if not data:
        raise HTTPException(400, "The recording is empty. Check your microphone.")
    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(413, "Recording is too large.")
    attempt_id = db.execute(
        "INSERT INTO attempts(task_id, section, kind, facts, status, created_at) VALUES(?,?,?,?,?,?)",
        (task["id"], "speaking", task["kind"], db.dumps({"choice": choice.strip()} if choice.strip() else {}), "pending", db.now()),
    )
    rel = f"audio/speaking/attempt_{attempt_id}.{ext}"
    path = db.home() / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    db.execute("UPDATE attempts SET audio_path=? WHERE id=?", (rel, attempt_id))
    job_id = jobs.start("grade-speaking", grading.grade_speaking, attempt_id)
    return {"attempt_id": attempt_id, "job_id": job_id}


class ObjectiveIn(BaseModel):
    task_id: int
    answers: dict[str, int | None]
    seconds_used: int = 0


@router.post("/objective/submit")
def submit_objective(body: ObjectiveIn):
    task = db.query_one("SELECT * FROM tasks WHERE id=?", (body.task_id,))
    if not task or task["section"] not in ("reading", "listening"):
        raise HTTPException(404, "Task not found")
    questions = task["payload"].get("questions", [])
    per_q = []
    for q in questions:
        chosen = body.answers.get(q["id"])
        per_q.append({"id": q["id"], "chosen": chosen, "answer_index": q["answer_index"], "correct": chosen == q["answer_index"]})
    correct = sum(1 for x in per_q if x["correct"])
    lvl = scoring.objective_level(task["section"], correct, len(questions))
    result = {
        "correct": correct,
        "total": len(questions),
        "level": lvl["level"],
        "level_label": lvl["label"],
        "raw38": lvl["raw38"],
        "clb": scoring.clb_label(lvl["level"]),
        "per_question": per_q,
        "seconds_used": body.seconds_used,
        "approximate": True,
    }
    attempt_id = db.execute(
        "INSERT INTO attempts(task_id, section, kind, response, result, overall, status, created_at) VALUES(?,?,?,?,?,?,?,?)",
        (task["id"], task["section"], task["kind"], json.dumps(body.answers), db.dumps(result), lvl["level"], "graded", db.now()),
    )
    return {"attempt_id": attempt_id, "result": result}


@router.get("/attempts")
def list_attempts(section: str | None = None, limit: int = 100):
    if section and section not in SECTION_KINDS:
        raise HTTPException(400, "Unknown section")
    sql = (
        "SELECT a.id, a.task_id, a.section, a.kind, a.overall, a.status, a.error, a.created_at, t.title, "
        "json_extract(a.result, '$.model') AS model, json_extract(a.result, '$.provider') AS provider "
        "FROM attempts a LEFT JOIN tasks t ON t.id=a.task_id "
    )
    params: tuple = ()
    if section:
        sql += "WHERE a.section=? "
        params = (section,)
    sql += "ORDER BY a.id DESC LIMIT ?"
    return db.query(sql, (*params, max(1, min(500, limit))))


@router.get("/attempts/{attempt_id}")
def get_attempt(attempt_id: int):
    attempt = db.query_one("SELECT * FROM attempts WHERE id=?", (attempt_id,))
    if not attempt:
        raise HTTPException(404, "Attempt not found")
    attempt["task"] = db.query_one("SELECT * FROM tasks WHERE id=?", (attempt["task_id"],)) if attempt["task_id"] else None
    if attempt["section"] in ("reading", "listening") and isinstance(attempt.get("response"), str):
        attempt["response"] = json.loads(attempt["response"])
    return attempt


@router.post("/attempts/{attempt_id}/regrade")
def regrade(attempt_id: int):
    attempt = db.query_one("SELECT * FROM attempts WHERE id=?", (attempt_id,))
    if not attempt or attempt["section"] not in ("writing", "speaking"):
        raise HTTPException(404, "Attempt not found")
    if attempt["status"] == "pending":
        raise HTTPException(409, "Already grading.")
    db.execute("DELETE FROM mistakes WHERE attempt_id=?", (attempt_id,))
    db.execute("UPDATE attempts SET status='pending', error=NULL WHERE id=?", (attempt_id,))
    fn = grading.grade_writing if attempt["section"] == "writing" else grading.grade_speaking
    return {"attempt_id": attempt_id, "job_id": jobs.start(f"grade-{attempt['section']}", fn, attempt_id)}


@router.delete("/attempts/{attempt_id}")
def delete_attempt(attempt_id: int):
    attempt = db.query_one("SELECT * FROM attempts WHERE id=?", (attempt_id,))
    if not attempt:
        raise HTTPException(404, "Attempt not found")
    if attempt.get("audio_path"):
        (db.home() / attempt["audio_path"]).unlink(missing_ok=True)
    db.execute("DELETE FROM attempts WHERE id=?", (attempt_id,))
    return {"ok": True}

