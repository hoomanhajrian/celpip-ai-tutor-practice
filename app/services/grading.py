"""Writing & Speaking grading pipeline.

facts (code) -> N independent Claude grades (structured) -> per-dimension median -> code-enforced caps
-> overall level computed in code -> saved with mistakes for the mistake bank.
"""

import contextvars
import statistics
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .. import config, db
from ..llm import claude
from ..schemas import SpeakingGrade, WritingGrade
from ..specs import DIMENSION_LABELS, SPEAKING_DIMENSIONS, SPEAKING_TASKS, WRITING_DIMENSIONS, WRITING_TASKS
from . import scoring, speech, textutil

RUBRIC_DIR = Path(__file__).resolve().parent.parent / "rubrics"


def _rubric(name: str) -> str:
    return (RUBRIC_DIR / f"{name}.md").read_text(encoding="utf-8")


# ---------------- prompts ----------------

def _anchors_block(section: str, kind: str) -> str:
    """Officially scored samples supplied by the user, used as few-shot calibration anchors."""
    rows = db.query(
        "SELECT * FROM calibration_samples WHERE section=? AND kind=? ORDER BY id DESC LIMIT 3", (section, kind)
    )
    if not rows:
        return ""
    out = ["\n\n# Calibration anchors\nThese responses were scored by official CELPIP raters. Match your scale to them."]
    for i, r in enumerate(rows, 1):
        official = r["official"] if isinstance(r["official"], dict) else {}
        scores = ", ".join(f"{DIMENSION_LABELS.get(k, k)} {v}" for k, v in official.items() if k != "overall" and v)
        out.append(
            f"\n## Anchor {i}\nTask: {r['prompt']}\nResponse:\n{r['response']}\n"
            f"Official overall level: {official.get('overall', '?')}" + (f" ({scores})" if scores else "")
        )
    return "\n".join(out)


def _task_text(task: dict) -> str:
    p = task["payload"]
    parts = [f"Title: {task['title']}", f"Scenario: {p.get('scenario', '')}".strip(), f"Instructions: {p.get('instructions', '')}"]
    if p.get("option_a"):
        parts.append(f"Option A: {p['option_a']}\nOption B: {p['option_b']}")
    for i, opt in enumerate(p.get("options") or []):
        parts.append(f"Option {i + 1}: {opt['name']} — " + "; ".join(opt.get("details", [])))
    if p.get("third_option"):
        t = p["third_option"]
        parts.append(f"Family member's preferred option: {t['name']} — " + "; ".join(t.get("details", [])))
    if p.get("scene_description"):
        parts.append(f"Picture shows: {p['scene_description']}")
    parts.append("Requirements to check:\n" + "\n".join(f"- {r}" for r in p.get("requirements", [])))
    if p.get("formality"):
        parts.append(f"Expected register: {p['formality']}")
    return "\n".join(x for x in parts if x and not x.endswith(": "))


def writing_facts(task: dict, text: str, seconds_used: int) -> dict:
    spec = WRITING_TASKS[task["kind"]]
    return {
        "word_count": textutil.word_count(text),
        "paragraphs": textutil.paragraph_count(text),
        "sentences": textutil.sentence_count(text),
        "word_range": f"{spec['min_words']}-{spec['max_words']}",
        "minutes_used": round(seconds_used / 60, 1),
        "time_limit_minutes": spec["minutes"],
    }


# ---------------- aggregation & caps ----------------

def apply_caps(scores: dict[str, int], facts: dict, requirements: list[dict], section: str) -> tuple[dict, list[str]]:
    """App rules that cap Task Fulfillment. Shown to the user; can be turned off in Settings."""
    if not config.get("apply_length_caps"):
        return scores, []
    scores = dict(scores)
    caps: list[tuple[int, str]] = []
    missing = sum(1 for r in requirements if r.get("addressed") == "no")
    if missing >= 2:
        caps.append((5, f"{missing} requirements not addressed"))
    elif missing == 1:
        caps.append((7, "1 requirement not addressed"))

    if section == "writing":
        wc = facts["word_count"]
        if wc < 100:
            caps.append((5, f"only {wc} words (150–200 expected)"))
        elif wc < 130:
            caps.append((7, f"only {wc} words (150–200 expected)"))
        elif wc < 150:
            caps.append((9, f"{wc} words, below the 150-word minimum"))
    else:
        pct = facts.get("time_used_pct", 100)
        if facts.get("word_count", 0) < 20:
            caps.append((4, "fewer than 20 words spoken"))
        elif pct < 50:
            caps.append((6, f"used only {pct}% of the speaking time"))
        elif pct < 75:
            caps.append((8, f"used only {pct}% of the speaking time"))

    applied = []
    for cap, reason in caps:
        if scores["task_fulfillment"] > cap:
            scores["task_fulfillment"] = cap
            applied.append(f"Task Fulfillment capped at {cap}: {reason}")
    if section == "speaking" and facts.get("word_count", 0) < 20:
        for d in scores:
            if scores[d] > 4:
                scores[d] = 4
        applied.append("All dimensions capped at 4: response too short to rate reliably")
    return scores, applied


def aggregate(grades: list, dims: list[str]) -> dict:
    """Median per dimension (conservative median_low for even counts); feedback from the pass closest to it."""
    per_dim = {d: [scoring.clamp_level(getattr(g, d).score) for g in grades] for d in dims}
    medians = {d: int(statistics.median_low(v)) for d, v in per_dim.items()}
    spread = {d: max(v) - min(v) for d, v in per_dim.items()}
    primary_idx = min(
        range(len(grades)),
        key=lambda i: sum(abs(per_dim[d][i] - medians[d]) for d in dims),
    )
    return {"medians": medians, "spread": spread, "passes": per_dim, "primary": grades[primary_idx]}


def _grade_passes(schema, system: str, user: str, purpose: str) -> tuple[list, list[dict]]:
    """Returns the grades and, for each pass, the usage row (which model and backend answered)."""
    passes = int(config.get("precise_passes")) if config.get("precise_mode") else 1
    passes = max(1, min(5, passes))
    effort = config.get("claude_effort_grading")

    def one(_):
        return claude.generate(schema, system, user, effort=effort, purpose=purpose)

    if passes == 1:
        results = [one(0)]
    else:
        with ThreadPoolExecutor(max_workers=passes) as pool:
            # Each pass runs for the same profile (its settings, usage log and Claude account).
            futures = [pool.submit(contextvars.copy_context().run, one, i) for i in range(passes)]
            results = [f.result() for f in futures]
    return [g for g, _u in results], [u or {} for _g, u in results]


IMPACT_ORDER = {"high": 0, "medium": 1, "low": 2}


def grader(usages: list[dict]) -> dict:
    """Which model(s) and backend graded: shown under every result."""
    models = [u.get("model") for u in usages if u.get("model")]
    provider = next((u.get("provider") for u in usages if u.get("provider")), None)
    model = max(set(models), key=models.count) if models else config.get("claude_model")
    return {"model": model, "models": sorted(set(models)) or [model], "provider": provider}


def _finalize(attempt_id: int, section: str, dims: list[str], grades: list, facts: dict, extra: dict,
              usages: list[dict] | None = None) -> dict:
    usages = usages or [{} for _ in grades]
    agg = aggregate(grades, dims)
    primary = agg["primary"]
    requirements = [r.model_dump() for r in primary.requirements_check]
    scores, caps = apply_caps(agg["medians"], facts, requirements, section)
    level, mean = scoring.overall_level(scores)

    dimensions = []
    for d in dims:
        ds = getattr(primary, d)
        dimensions.append({
            "key": d,
            "label": DIMENSION_LABELS[d],
            "score": scores[d],
            "model_score": agg["medians"][d],
            "passes": agg["passes"][d],
            "spread": agg["spread"][d],
            "evidence": ds.evidence,
            "reasoning": ds.reasoning,
            "next_level_tip": ds.next_level_tip,
        })
    result = {
        "overall": level,
        "overall_mean": mean,
        "clb": scoring.clb_label(level),
        "dimensions": dimensions,
        "requirements": requirements,
        "caps_applied": caps,
        "passes": len(grades),
        "low_confidence": any(v > 1 for v in agg["spread"].values()),
        # Biggest effect on the score first; the grader's own order within each group.
        "mistakes": [m.model_dump() for m in sorted(primary.mistakes, key=lambda m: IMPACT_ORDER.get(m.impact, 3))],
        "strengths": primary.strengths,
        "model_answer": primary.model_answer,
        **grader(usages),
        **extra,
    }
    for i, (g, u) in enumerate(zip(grades, usages, strict=True)):
        db.execute(
            "INSERT INTO grades(attempt_id, provider, model, purpose, payload, created_at) VALUES(?,?,?,?,?,?)",
            (attempt_id, u.get("provider") or "claude", u.get("model") or result["model"], f"{section}-pass{i + 1}",
             g.model_dump_json(), db.now()),
        )
    for m in primary.mistakes:
        db.execute(
            "INSERT INTO mistakes(attempt_id, section, category, quote, fix, why, impact, created_at) VALUES(?,?,?,?,?,?,?,?)",
            (attempt_id, section, m.category, m.quote, m.fix, m.why, m.impact, db.now()),
        )
    db.execute(
        "UPDATE attempts SET result=?, overall=?, status='graded', error=NULL WHERE id=?",
        (db.dumps(result), level, attempt_id),
    )
    return result


# ---------------- entry points (run inside background jobs) ----------------

def grade_writing(job, attempt_id: int) -> dict:
    attempt = db.query_one("SELECT * FROM attempts WHERE id=?", (attempt_id,))
    task = db.query_one("SELECT * FROM tasks WHERE id=?", (attempt["task_id"],))
    facts = attempt["facts"]
    system = _rubric("writing") + _anchors_block("writing", task["kind"])
    user = (
        f"# Task ({WRITING_TASKS[task['kind']]['name']})\n{_task_text(task)}\n\n"
        f"# FACTS (computed by software)\n" + "\n".join(f"- {k}: {v}" for k, v in facts.items()) +
        f"\n\n# Response\n<response>\n{attempt['response']}\n</response>"
    )
    passes = int(config.get("precise_passes")) if config.get("precise_mode") else 1
    job.progress(0.1, f"Grading with {claude.provider_name()} ({passes} pass{'es' if passes > 1 else ''})…")
    try:
        grades, usages = _grade_passes(WritingGrade, system, user, "grade-writing")
    except Exception as e:
        db.execute("UPDATE attempts SET status='failed', error=? WHERE id=?", (str(e), attempt_id))
        raise
    job.progress(0.9, "Saving results…")
    _finalize(attempt_id, "writing", WRITING_DIMENSIONS, grades, facts, {}, usages)
    return {"attempt_id": attempt_id}


def grade_speaking(job, attempt_id: int) -> dict:
    attempt = db.query_one("SELECT * FROM attempts WHERE id=?", (attempt_id,))
    task = db.query_one("SELECT * FROM tasks WHERE id=?", (attempt["task_id"],))
    spec = SPEAKING_TASKS[task["kind"]]
    extra_info = attempt["facts"] or {}
    try:
        job.progress(0.05, "Transcribing your recording locally (Whisper)…")
        tr = speech.transcribe(db.home() / attempt["audio_path"])
        facts = speech.fluency_metrics(tr["words"], spec["speak"], tr["duration"])
        db.execute(
            "UPDATE attempts SET transcript=?, facts=? WHERE id=?",
            (tr["text"], db.dumps({**extra_info, **facts, "words": tr["words"]}), attempt_id),
        )

        if facts["word_count"] < 3:
            raise claude.LLMError(
                "No speech was detected in your recording. Check that the right microphone is selected "
                "and not muted, then try the task again."
            )

        fact_lines = {k: v for k, v in facts.items() if k not in ("pause_list",)}
        low = ", ".join(f"{w['word']} ({w['confidence']})" for w in facts["low_confidence_words"]) or "none"
        longest = ", ".join(f"{p['seconds']}s after '{p['after']}'" for p in facts["pause_list"][:5]) or "none"
        choice = extra_info.get("choice")
        system = _rubric("speaking") + _anchors_block("speaking", task["kind"])
        user = (
            f"# Task ({spec['name']}; preparation {spec['prep']}s, speaking {spec['speak']}s)\n{_task_text(task)}\n"
            + (f"\nThe test-taker chose: {choice}\n" if choice else "")
            + "\n# FACTS (computed by software from word timings; approximate)\n"
            + "\n".join(f"- {k}: {v}" for k, v in fact_lines.items() if k != "low_confidence_words")
            + f"\n- longest pauses: {longest}\n- low-confidence words (word, confidence 0-1): {low}\n"
            + f"\n# Transcript\n<transcript>\n{tr['text'] or '(no speech detected)'}\n</transcript>"
        )
        passes = int(config.get("precise_passes")) if config.get("precise_mode") else 1
        job.progress(0.5, f"Grading with {claude.provider_name()} ({passes} pass{'es' if passes > 1 else ''})…")
        grades, usages = _grade_passes(SpeakingGrade, system, user, "grade-speaking")
    except Exception as e:
        db.execute("UPDATE attempts SET status='failed', error=? WHERE id=?", (str(e), attempt_id))
        raise
    job.progress(0.95, "Saving results…")
    _finalize(
        attempt_id, "speaking", SPEAKING_DIMENSIONS, grades, facts,
        {"listenability_basis": "transcript + timing metrics + recognizer confidence (no audio judgement)"}, usages,
    )
    return {"attempt_id": attempt_id}


def restart(attempt_id: int) -> str:
    """Grade a Writing or Speaking answer again (Re-grade, or a retry after a failed grading). Returns the job id."""
    from . import jobs

    attempt = db.query_one("SELECT * FROM attempts WHERE id=?", (attempt_id,))
    if not attempt or attempt["section"] not in ("writing", "speaking"):
        raise KeyError(attempt_id)
    if attempt["status"] == "pending":
        raise ValueError("Already grading.")
    db.execute("DELETE FROM mistakes WHERE attempt_id=?", (attempt_id,))
    db.execute("UPDATE attempts SET status='pending', error=NULL WHERE id=?", (attempt_id,))
    fn = grade_writing if attempt["section"] == "writing" else grade_speaking
    return jobs.start(f"grade-{attempt['section']}", fn, attempt_id)
