"""Practice-content generation.

Writing/Speaking: one structured Claude call (+ an SVG picture for Speaking Tasks 3, 4 and 8).
Reading/Listening: generate -> code checks (evidence quotes, markers, counts) -> independent solver answers without the
key -> one repair round -> drop anything still failing. So every answer key that reaches you has been double-checked.
"""

import re

from .. import config, db, prompts
from ..llm import claude
from ..schemas import ListeningSet, ReadingSet, SolverResult, SpeakingTaskGen, WritingTaskGen
from ..specs import (LISTENING_PARTS, READING_PARTS, SECTION_KINDS, SPEAKING_TASKS, WRITING_TASKS, section_of,
                     spec_for)
from . import textutil, tts

MIN_KEEP_FRACTION = 0.6


def _recent_titles(section: str) -> list[str]:
    return [r["title"] for r in db.query(
        "SELECT title FROM tasks WHERE section=? AND status='ready' ORDER BY id DESC LIMIT 25", (section,))]


def _topic(section: str) -> tuple[str, str]:
    """A topic area this section has used least so far, so a month of practice keeps varying."""
    used: dict[str, int] = {}
    for r in db.query("SELECT json_extract(payload, '$.topic_seed') seed FROM tasks WHERE section=? AND status='ready'",
                      (section,)):
        if r["seed"]:
            used[r["seed"]] = used.get(r["seed"], 0) + 1
    return prompts.topic_hint(_recent_titles(section), used)


def least_practised_kind(section: str) -> str:
    """The task type in this section you have had least of: attempts plus tasks you haven't tried yet.

    Ties go to test order, so a new user works through Part 1, Part 2, ... in turn. The unscored
    Speaking practice task is never picked.
    """
    kinds = [k for k in SECTION_KINDS[section] if k != "s0"]
    load = dict.fromkeys(kinds, 0)
    for r in db.query("SELECT kind, COUNT(*) n FROM attempts WHERE section=? GROUP BY kind", (section,)):
        if r["kind"] in load:
            load[r["kind"]] += r["n"]
    for r in db.query(
        "SELECT kind, COUNT(*) n FROM tasks t WHERE section=? AND status IN ('ready', 'generating') "
        "AND NOT EXISTS (SELECT 1 FROM attempts a WHERE a.task_id=t.id) GROUP BY kind",
        (section,),
    ):
        if r["kind"] in load:
            load[r["kind"]] += r["n"]
    return min(kinds, key=lambda k: (load[k], kinds.index(k)))


def create_placeholder(kind: str) -> int:
    section = section_of(kind)
    return db.execute(
        "INSERT INTO tasks(section, kind, title, payload, status, created_at) VALUES(?,?,?,?,?,?)",
        (section, kind, f"Generating {spec_for(kind)['name']}…", "{}", "generating", db.now()),
    )


def _save(task_id: int, title: str, payload: dict) -> None:
    used = claude.last_usage.get()
    if used and "generated_by" not in payload:
        payload = {**payload, "generated_by": {"model": used["model"], "provider": used["provider"]}}
    db.execute(
        "UPDATE tasks SET title=?, payload=?, status='ready', error=NULL WHERE id=?",
        (title, db.dumps(payload), task_id),
    )


def run_generation(job, kind: str, task_id: int) -> dict:
    try:
        section = section_of(kind)
        if section == "writing":
            _gen_writing(job, kind, task_id)
        elif section == "speaking":
            _gen_speaking(job, kind, task_id)
        else:
            _gen_objective(job, section, kind, task_id)
    except Exception as e:
        db.execute("UPDATE tasks SET status='failed', error=? WHERE id=?", (str(e), task_id))
        raise
    return {"task_id": task_id}


# ---------------- writing & speaking ----------------

def _gen_writing(job, kind: str, task_id: int) -> None:
    spec = WRITING_TASKS[kind]
    job.progress(0.1, f"{claude.provider_name()} is writing a new task…")
    seed, hint = _topic("writing")
    user = f"Create one {spec['name']} task.\n{hint}"
    task, _ = claude.generate(
        WritingTaskGen, prompts.WRITING_TASK_SYSTEM, user,
        effort=config.get("claude_effort_generation"), purpose="generate-writing",
    )
    payload = task.model_dump()
    if kind == "w1":
        payload["option_a"] = payload["option_b"] = ""
    payload["topic_seed"] = seed
    _save(task_id, task.title, payload)


def _gen_speaking(job, kind: str, task_id: int) -> None:
    spec = SPEAKING_TASKS[kind]
    job.progress(0.1, f"{claude.provider_name()} is writing a new task…")
    seed, hint = _topic("speaking")
    user = f"Create one {spec['name']} task.\n{hint}"
    task, _ = claude.generate(
        SpeakingTaskGen, prompts.SPEAKING_TASK_SYSTEM, user,
        effort=config.get("claude_effort_generation"), purpose="generate-speaking",
    )
    payload = task.model_dump()
    if spec["image"] and config.get("scene_illustrations") and task.scene_description:
        job.progress(0.45, f"{claude.provider_name()} is drawing the picture…")
        try:
            payload["image"] = _draw_scene(task_id, task.scene_description)
        except claude.LLMError as e:
            payload["image_error"] = str(e)
    payload["topic_seed"] = seed
    _save(task_id, task.title, payload)


_SVG_DANGEROUS = [
    (re.compile(r"<script\b.*?</script\s*>", re.S | re.I), ""),
    (re.compile(r"<foreignObject\b.*?</foreignObject\s*>", re.S | re.I), ""),
    (re.compile(r"\son[a-z]+\s*=\s*(\"[^\"]*\"|'[^']*')", re.I), ""),
    (re.compile(r"(xlink:)?href\s*=\s*(\"(?!#)[^\"]*\"|'(?!#)[^']*')", re.I), ""),
]


def sanitize_svg(text: str) -> str:
    start, end = text.find("<svg"), text.rfind("</svg>")
    if start == -1 or end == -1:
        raise claude.LLMError(f"{claude.provider_name()} did not return a valid picture.")
    svg = text[start:end + len("</svg>")]
    for pattern, repl in _SVG_DANGEROUS:
        svg = pattern.sub(repl, svg)
    if 'xmlns="http://www.w3.org/2000/svg"' not in svg:
        svg = svg.replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg"', 1)
    return svg


def _draw_scene(task_id: int, description: str) -> str:
    text, _ = claude.generate_text(
        prompts.SVG_SYSTEM, f"Draw this scene:\n{description}",
        effort=config.get("claude_effort_light"), purpose="draw-scene", max_tokens=32000,
    )
    name = f"task_{task_id}.svg"
    (db.image_dir() / name).write_text(sanitize_svg(text), encoding="utf-8")
    return name


# ---------------- reading & listening ----------------

def material_text(section: str, s) -> str:
    """The material as a test-taker sees it (no answer key)."""
    out = []
    if section == "reading":
        for p in s.passages:
            out.append(f"## {p.label} [{p.id}]\n{p.text}")
            if p.diagram:
                d = p.diagram
                out.append(f"Diagram: {d.title}\n| " + " | ".join(d.columns) + " |")
                out.extend("| " + " | ".join(r) + " |" for r in d.rows)
                out.extend(f"Note: {n}" for n in d.notes)
    else:
        names = {sp.id: f"{sp.name} ({sp.role})" for sp in s.speakers}
        out.append(f"Context: {s.context}")
        for seg in s.segments:
            out.append(f"## {seg.label} [{seg.id}]")
            out.extend(f"{names.get(ln.speaker, ln.speaker)}: {ln.text}" for ln in seg.lines)
    return "\n".join(out)


def questions_text(s) -> str:
    out = []
    for q in s.questions:
        opts = "\n".join(f"  {i}) {o}" for i, o in enumerate(q.options))
        out.append(f"{q.id} [{q.passage_id or 'any'}] {q.prompt}\n{opts}")
    return "\n".join(out)


def check_set(section: str, kind: str, s) -> tuple[dict[str, str], list[str]]:
    """Code-level checks. Returns (per-question issues, global issues)."""
    issues: dict[str, str] = {}
    global_issues: list[str] = []
    spec = spec_for(kind)

    if section == "reading":
        corpus_parts = []
        for p in s.passages:
            corpus_parts.append(p.text)
            if p.diagram:
                corpus_parts += [p.diagram.title, *p.diagram.columns, *[c for r in p.diagram.rows for c in r], *p.diagram.notes]
        corpus = "\n".join(corpus_parts)
        all_passage_text = "\n".join(p.text for p in s.passages)
    else:
        corpus = "\n".join(ln.text for seg in s.segments for ln in seg.lines)
        all_passage_text = corpus
        if len(s.segments) != spec["segments"]:
            global_issues.append(f"Expected {spec['segments']} segment(s), got {len(s.segments)}.")
        ids = {sp.id for sp in s.speakers}
        bad = {ln.speaker for seg in s.segments for ln in seg.lines} - ids
        if bad:
            global_issues.append(f"Lines use unknown speaker ids {sorted(bad)}.")

    if len(s.questions) != spec["questions"]:
        global_issues.append(f"Expected {spec['questions']} questions, got {len(s.questions)}.")

    seen_ids = set()
    for q in s.questions:
        problems = []
        if q.id in seen_ids:
            problems.append("duplicate question id")
        seen_ids.add(q.id)
        if not 3 <= len(q.options) <= 5:
            problems.append(f"has {len(q.options)} options (need 3-5)")
        if len({textutil.normalize(o) for o in q.options}) != len(q.options):
            problems.append("options are not all different")
        if not 0 <= q.answer_index < len(q.options):
            problems.append("answer_index out of range")
            issues[q.id] = "; ".join(problems)
            continue
        if q.blank:
            count = all_passage_text.count(f"[[{q.id}]]")
            if count != 1:
                problems.append(f"inline marker [[{q.id}]] appears {count} times (need exactly 1)")
        correct = q.options[q.answer_index]
        if q.evidence_quote.strip():
            if not textutil.quote_in(q.evidence_quote, corpus):
                problems.append("evidence_quote is not found verbatim in the material")
        elif "not given" not in correct.lower():
            problems.append("evidence_quote is empty but the answer is not 'not given'")
        if problems:
            issues[q.id] = "; ".join(problems)
    return issues, global_issues


def solve(section: str, s) -> SolverResult:
    user = (
        f"# Material\n{material_text(section, s)}\n\n# Questions\n{questions_text(s)}\n\n"
        "Inline blanks [[qN]] in a passage correspond to question qN."
    )
    result, _ = claude.generate(
        SolverResult, prompts.SOLVER_SYSTEM, user,
        effort=config.get("claude_effort_generation"), purpose=f"verify-{section}",
    )
    return result


def solver_issues(s, result: SolverResult) -> dict[str, str]:
    by_id = {a.id: a for a in result.answers}
    out = {}
    for q in s.questions:
        a = by_id.get(q.id)
        if a is None:
            out[q.id] = "independent solver could not answer it"
        elif a.answer_index != q.answer_index:
            out[q.id] = (f"independent solver chose option {a.answer_index} "
                         f"('{q.options[a.answer_index] if 0 <= a.answer_index < len(q.options) else '?'}') "
                         f"but the key says {q.answer_index}; the question is ambiguous or the key is wrong")
        elif not a.confident:
            out[q.id] = "independent solver found two options defensible; make the correct one unambiguous"
    return out


def _all_issues(section, kind, s, job, stage: str, frac: float) -> tuple[dict, list]:
    issues, global_issues = check_set(section, kind, s)
    job.progress(frac, f"{stage}: independent check of the answer key…")
    for qid, msg in solver_issues(s, solve(section, s)).items():
        issues[qid] = f"{issues[qid]}; {msg}" if qid in issues else msg
    return issues, global_issues


def _drop_questions(section: str, s, bad_ids: set[str]):
    """Remove failing questions; fill their inline blanks with the keyed answer so the passage still reads well."""
    keep = [q for q in s.questions if q.id not in bad_ids]
    if section == "reading":
        for q in s.questions:
            if q.id in bad_ids and q.blank and 0 <= q.answer_index < len(q.options):
                for p in s.passages:
                    p.text = p.text.replace(f"[[{q.id}]]", q.options[q.answer_index])
    s.questions = keep
    return s


def _gen_objective(job, section: str, kind: str, task_id: int) -> None:
    spec = READING_PARTS[kind] if section == "reading" else LISTENING_PARTS[kind]
    schema = ReadingSet if section == "reading" else ListeningSet
    system = prompts.reading_system(kind) if section == "reading" else prompts.listening_system(kind)
    effort = config.get("claude_effort_generation")

    job.progress(0.05, f"{claude.provider_name()} is writing {spec['name']}…")
    seed, hint = _topic(section)
    user = f"Create one complete set for {spec['name']}.\n{hint}"
    s, _ = claude.generate(schema, system, user, effort=effort, purpose=f"generate-{section}", max_tokens=32000)

    issues, global_issues = _all_issues(section, kind, s, job, "Quality check", 0.35)
    repaired = False
    if issues or global_issues:
        job.progress(0.5, f"Fixing {len(issues) + len(global_issues)} problem(s) found by the checks…")
        problem_list = [f"- {qid}: {msg}" for qid, msg in issues.items()] + [f"- {g}" for g in global_issues]
        user = f"# Set to fix\n{s.model_dump_json()}\n\n# Problems\n" + "\n".join(problem_list)
        s, _ = claude.generate(schema, system + prompts.REPAIR_SYSTEM_SUFFIX, user,
                               effort=effort, purpose=f"repair-{section}", max_tokens=32000)
        repaired = True
        issues, global_issues = _all_issues(section, kind, s, job, "Re-check", 0.65)

    dropped = sorted(issues)
    if dropped:
        s = _drop_questions(section, s, set(dropped))
    if len(s.questions) < spec["questions"] * MIN_KEEP_FRACTION:
        raise claude.LLMError("The generated set failed quality checks. Please try generating again.")
    if section == "listening":
        known = {sp.id for sp in s.speakers}
        for seg in s.segments:
            for ln in seg.lines:
                if ln.speaker not in known:
                    ln.speaker = s.speakers[0].id

    payload = s.model_dump()
    payload["topic_seed"] = seed
    payload["quality"] = {
        "verified": True,
        "repaired": repaired,
        "dropped_questions": dropped,
        "notes": global_issues,
    }
    if section == "listening":
        _save(task_id, s.title, payload)  # usable even if audio synthesis fails (browser voice fallback)
        if config.get("tts_engine") == "kokoro" and tts.available():
            job.progress(0.75, "Recording the audio locally (Kokoro voices)…")
            payload["audio"], payload["voices"] = tts.synthesize_listening(task_id, s, job)
    _save(task_id, s.title, payload)
