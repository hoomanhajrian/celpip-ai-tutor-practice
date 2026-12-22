"""Progress dashboard, mistake bank and correction drills."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import config, db, prompts
from ..llm import claude
from ..schemas import DrillCheck
from ..services import scoring
from ..specs import DIMENSION_LABELS, SECTION_KINDS

router = APIRouter(prefix="/api")


@router.get("/progress")
def progress():
    target = config.get("target_level")
    sections = {}
    for section in SECTION_KINDS:
        rows = db.query(
            "SELECT id, kind, overall, created_at, result FROM attempts WHERE section=? AND status='graded' "
            "AND overall IS NOT NULL ORDER BY id ASC",
            (section,),
        )
        series = [{"id": r["id"], "kind": r["kind"], "level": r["overall"], "date": r["created_at"]} for r in rows]
        recent = [r["overall"] for r in rows[-5:]]
        dims: dict[str, list[int]] = {}
        for r in rows[-10:]:
            for d in (r["result"] or {}).get("dimensions", []) if isinstance(r["result"], dict) else []:
                dims.setdefault(d["key"], []).append(d["score"])
        recent_avg = round(sum(recent) / len(recent), 1) if recent else None
        sections[section] = {
            "attempts": len(rows),
            "latest": rows[-1]["overall"] if rows else None,
            "recent_average": recent_avg,
            "clb": scoring.clb_label(round(recent_avg)) if recent_avg else "—",
            "series": series[-60:],
            "dimensions": [
                {"key": k, "label": DIMENSION_LABELS.get(k, k), "average": round(sum(v) / len(v), 1), "n": len(v)}
                for k, v in dims.items()
            ],
            "on_target": recent_avg is not None and recent_avg >= target,
        }
    categories = db.query(
        "SELECT category, COUNT(*) n FROM mistakes WHERE resolved=0 GROUP BY category ORDER BY n DESC"
    )
    return {"target": target, "sections": sections, "mistake_categories": categories}


@router.get("/mistakes")
def mistakes(category: str | None = None, resolved: int = 0, section: str | None = None, impact: str | None = None,
             limit: int = 200):
    sql = "SELECT m.*, a.kind FROM mistakes m LEFT JOIN attempts a ON a.id=m.attempt_id WHERE m.resolved=? "
    params: list = [1 if resolved else 0]
    if category:
        sql += "AND m.category=? "
        params.append(category)
    if section:
        sql += "AND m.section=? "
        params.append(section)
    if impact in ("high", "medium", "low"):
        sql += "AND m.impact=? "
        params.append(impact)
    # The ones that would raise the score most come first (older, unrated ones last), newest first within each.
    sql += "ORDER BY CASE m.impact WHEN 'high' THEN 0 WHEN 'medium' THEN 1 WHEN 'low' THEN 2 ELSE 3 END, m.id DESC LIMIT ?"
    params.append(max(1, min(1000, limit)))
    return db.query(sql, tuple(params))


class MistakePatch(BaseModel):
    resolved: bool


@router.patch("/mistakes/{mistake_id}")
def patch_mistake(mistake_id: int, body: MistakePatch):
    db.execute("UPDATE mistakes SET resolved=? WHERE id=?", (1 if body.resolved else 0, mistake_id))
    return {"ok": True}


class DrillIn(BaseModel):
    attempt: str


@router.post("/mistakes/{mistake_id}/drill")
def drill(mistake_id: int, body: DrillIn):
    m = db.query_one("SELECT * FROM mistakes WHERE id=?", (mistake_id,))
    if not m:
        raise HTTPException(404, "Mistake not found")
    if not body.attempt.strip():
        raise HTTPException(400, "Type your corrected sentence first.")
    user = (
        f"Original (with error): {m['quote']}\nError type: {m['category']}\nReference fix: {m['fix']}\n"
        f"Rule: {m['why']}\n\nLearner's new version: {body.attempt.strip()}"
    )
    try:
        check, _ = claude.generate(
            DrillCheck, prompts.DRILL_SYSTEM, user, effort=config.get("claude_effort_light"), purpose="drill", max_tokens=4000
        )
    except claude.LLMError as e:
        raise HTTPException(502, str(e)) from e
    if check.correct:
        db.execute("UPDATE mistakes SET resolved=1 WHERE id=?", (mistake_id,))
    return check.model_dump()
