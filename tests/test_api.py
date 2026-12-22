"""End-to-end API flows with Claude mocked (no network, no cost)."""

import time

import pytest
from helpers import local_client

from app import db
from app.llm import claude
from app.main import app
from app.services import generation
from app.specs import section_of
from app.schemas import (DimensionScore, Mistake, Passage, Question, ReadingSet, RequirementCheck, SolverAnswer,
                         SolverResult, WritingGrade, WritingTaskGen)

client = local_client(app)


def wait_job(job_id, timeout=10):
    end = time.time() + timeout
    while time.time() < end:
        job = client.get(f"/api/jobs/{job_id}").json()
        if job["status"] in ("done", "failed"):
            return job
        time.sleep(0.05)
    raise AssertionError("job did not finish")


def fake_writing_grade(score):
    dim = DimensionScore(evidence=["Dear Ms. Lee"], reasoning="ok", score=score, next_level_tip="tip")
    return WritingGrade(
        requirements_check=[RequirementCheck(requirement="Describe", addressed="fully", note="")],
        content_coherence=dim, vocabulary=dim, readability=dim, task_fulfillment=dim,
        mistakes=[Mistake(quote="has been broke", category="grammar", fix="has been broken", why="past participle", impact="high")],
        strengths=["clear purpose"], model_answer="Dear Ms. Lee, ...",
    )


@pytest.fixture
def mock_claude(monkeypatch):
    calls = []

    def generate(schema, system, user, **kw):
        calls.append((schema.__name__, kw.get("purpose")))
        if schema is WritingTaskGen:
            return WritingTaskGen(title="Broken Parking Gate", scenario="The gate is broken.", recipient="Property manager",
                                  formality="formal", instructions="Write an email…", requirements=["a", "b", "c"],
                                  option_a="", option_b=""), {}
        if schema is WritingGrade:
            return fake_writing_grade(9 + len(calls) % 2), {}
        if schema is ReadingSet:
            return ReadingSet(title="Pool Letter", instructions="Read.", passages=[
                Passage(id="p1", label="Letter", text="The pool opens at six every morning.", diagram=None)],
                questions=[Question(id=f"q{i}", passage_id="p1", blank=False, prompt="When?", options=["6", "7", "8", "9"],
                                    answer_index=0, evidence_quote="opens at six", explanation="e") for i in range(1, 12)]), {}
        if schema is SolverResult:
            # The solver disagrees on q11 twice, so it must be dropped after the repair round.
            return SolverResult(answers=[SolverAnswer(id=f"q{i}", answer_index=0 if i != 11 else 1, confident=True)
                                         for i in range(1, 12)]), {}
        raise AssertionError(schema)

    monkeypatch.setattr(claude, "generate", generate)
    return calls


def test_writing_generate_submit_grade(mock_claude):
    r = client.post("/api/tasks/generate", json={"kind": "w1"}).json()
    assert wait_job(r["job_id"])["status"] == "done"
    task = client.get(f"/api/tasks/{r['task_id']}").json()
    assert task["status"] == "ready" and task["payload"]["formality"] == "formal"

    text = "Dear Ms. Lee,\n\nThe gate has been broke for two weeks. " + "word " * 160
    r = client.post("/api/writing/submit", json={"task_id": task["id"], "text": text, "seconds_used": 1200}).json()
    job = wait_job(r["job_id"])
    assert job["status"] == "done", job
    attempt = client.get(f"/api/attempts/{r['attempt_id']}").json()
    assert attempt["status"] == "graded"
    result = attempt["result"]
    assert result["overall"] in (9, 10) and result["clb"].startswith("CLB")
    assert attempt["facts"]["word_count"] > 150
    assert client.get("/api/mistakes").json()[0]["fix"] == "has been broken"
    prog = client.get("/api/progress").json()
    assert prog["sections"]["writing"]["attempts"] >= 1


def test_precise_mode_runs_multiple_passes(mock_claude):
    client.put("/api/settings", json={"precise_mode": True, "precise_passes": 3})
    try:
        r = client.post("/api/tasks/generate", json={"kind": "w1"}).json()
        wait_job(r["job_id"])
        text = "Dear Ms. Lee,\n\n" + "word " * 170
        r = client.post("/api/writing/submit", json={"task_id": r["task_id"], "text": text}).json()
        wait_job(r["job_id"])
        result = client.get(f"/api/attempts/{r['attempt_id']}").json()["result"]
        assert result["passes"] == 3
        assert len(result["dimensions"][0]["passes"]) == 3
    finally:
        client.put("/api/settings", json={"precise_mode": False})


def test_reading_generation_verifies_and_drops_bad_items(mock_claude):
    r = client.post("/api/tasks/generate", json={"kind": "r1"}).json()
    job = wait_job(r["job_id"])
    assert job["status"] == "done", job
    task = client.get(f"/api/tasks/{r['task_id']}").json()
    q = task["payload"]["quality"]
    assert q["repaired"] is True and q["dropped_questions"] == ["q11"]
    assert len(task["payload"]["questions"]) == 10

    answers = {f"q{i}": 0 for i in range(1, 11)}
    answers["q3"] = 2
    res = client.post("/api/objective/submit", json={"task_id": task["id"], "answers": answers}).json()["result"]
    assert res["correct"] == 9 and res["total"] == 10 and res["approximate"] is True


def test_errors_are_reported(mock_claude):
    assert client.post("/api/tasks/generate", json={"kind": "zz"}).status_code == 400
    assert client.get("/api/tasks/99999").status_code == 404
    assert client.post("/api/writing/submit", json={"task_id": 99999, "text": "x"}).status_code == 404


def test_llm_failure_marks_task_failed(monkeypatch):
    def boom(*a, **k):
        raise claude.LLMError("Claude rejected the API key.")
    monkeypatch.setattr(claude, "generate", boom)
    r = client.post("/api/tasks/generate", json={"kind": "w2"}).json()
    job = wait_job(r["job_id"])
    assert job["status"] == "failed" and "API key" in job["error"]
    assert client.get(f"/api/tasks/{r['task_id']}").json()["status"] == "failed"


def _kind_load(kind):
    """Attempts at this task type plus its tasks not tried yet (what the section-wide generate balances)."""
    attempts = db.query_one("SELECT COUNT(*) n FROM attempts WHERE kind=?", (kind,))["n"]
    untried = db.query_one("SELECT COUNT(*) n FROM tasks t WHERE kind=? AND status IN ('ready', 'generating') "
                           "AND NOT EXISTS (SELECT 1 FROM attempts a WHERE a.task_id=t.id)", (kind,))["n"]
    return attempts + untried


def _add_ready_task(kind, n=1):
    section = section_of(kind)
    for _ in range(n):
        db.execute("INSERT INTO tasks(section, kind, title, payload, status, created_at) VALUES(?,?,?,?,?,?)",
                   (section, kind, f"Seeded {kind}", "{}", "ready", db.now()))


def _level_out(kinds):
    """Give every kind the same load, whatever earlier tests created."""
    top = max(_kind_load(k) for k in kinds)
    for k in kinds:
        _add_ready_task(k, top - _kind_load(k))


@pytest.fixture
def fake_generation(monkeypatch):
    def run_generation(job, kind, task_id):
        db.execute("UPDATE tasks SET status='ready', title=? WHERE id=?", (f"Fake {kind}", task_id))
        return {"task_id": task_id}
    monkeypatch.setattr(generation, "run_generation", run_generation)


def test_generate_for_a_section_picks_the_least_practised_type(fake_generation):
    kinds = [f"l{i}" for i in range(1, 7)]
    _level_out(kinds)
    picked = []
    for _ in kinds:
        r = client.post("/api/tasks/generate", json={"section": "listening"})
        assert r.status_code == 200
        out = r.json()
        assert out["section"] == "listening" and out["name"].startswith("Part ")
        assert wait_job(out["job_id"])["status"] == "done"
        picked.append(out["kind"])
    assert picked == kinds  # ties go to test order, and each new task adds to its type's load

    _add_ready_task("l1")
    _add_ready_task("l2")
    assert client.post("/api/tasks/generate", json={"section": "listening"}).json()["kind"] == "l3"


def test_generate_for_speaking_never_picks_the_practice_task(fake_generation):
    _level_out([f"s{i}" for i in range(1, 9)])
    out = client.post("/api/tasks/generate", json={"section": "speaking"}).json()
    assert out["kind"] == "s1"
    wait_job(out["job_id"])


def test_generate_needs_a_known_kind_or_section(fake_generation):
    assert client.post("/api/tasks/generate", json={"section": "maths"}).status_code == 400
    assert client.post("/api/tasks/generate", json={}).status_code == 400
    out = client.post("/api/tasks/generate", json={"kind": "r2", "section": "listening"}).json()
    assert out["kind"] == "r2" and out["section"] == "reading"  # an explicit kind wins
    wait_job(out["job_id"])


def test_security_headers():
    r = client.get("/")
    assert "script-src 'self'" in r.headers["content-security-policy"]


def test_results_say_which_model_graded_and_rank_mistakes(monkeypatch):
    """Every result records the model and backend that actually answered, and mistakes come biggest-impact first."""
    used = {"model": "gemini-helium-high", "provider": "antigravity"}

    def generate(schema, system, user, **kw):
        claude.last_usage.set(used)  # what claude.generate records for each call
        if schema is WritingTaskGen:
            return WritingTaskGen(title="Noisy Gym", scenario="The gym is loud.", recipient="Manager", formality="formal",
                                  instructions="Write an email…", requirements=["a", "b", "c"], option_a="", option_b=""), used
        grade = fake_writing_grade(9)
        grade.mistakes = [Mistake(quote="teh", category="spelling", fix="the", why="typo", impact="low"),
                          Mistake(quote="I am agree", category="grammar", fix="I agree", why="agree is a verb", impact="high"),
                          Mistake(quote="very much people", category="word_choice", fix="many people", why="count noun",
                                  impact="medium")]
        return grade, used

    monkeypatch.setattr(claude, "generate", generate)
    r = client.post("/api/tasks/generate", json={"kind": "w1"}).json()
    assert wait_job(r["job_id"])["status"] == "done"
    task = client.get(f"/api/tasks/{r['task_id']}").json()
    assert task["payload"]["generated_by"] == used  # the model that wrote the task
    text = "Dear Manager,\n\nI am agree that teh gym is loud. " + "word " * 160
    r = client.post("/api/writing/submit", json={"task_id": task["id"], "text": text, "seconds_used": 900}).json()
    assert wait_job(r["job_id"])["status"] == "done"
    result = client.get(f"/api/attempts/{r['attempt_id']}").json()["result"]
    assert result["model"] == "gemini-helium-high" and result["provider"] == "antigravity"
    assert [m["impact"] for m in result["mistakes"]] == ["high", "medium", "low"]
    rows = db.query("SELECT provider, model FROM grades WHERE attempt_id=?", (r["attempt_id"],))
    assert rows == [{"provider": "antigravity", "model": "gemini-helium-high"}]
    bank = [m for m in client.get("/api/mistakes?section=writing").json() if m["attempt_id"] == r["attempt_id"]]
    assert [m["impact"] for m in bank] == ["high", "medium", "low"]
    assert [m["quote"] for m in client.get("/api/mistakes?impact=high").json()][:1] == ["I am agree"]


def test_old_databases_get_the_impact_column(tmp_path):
    import sqlite3

    with sqlite3.connect(tmp_path / "celpip.db") as c:
        c.execute("CREATE TABLE mistakes (id INTEGER PRIMARY KEY, attempt_id INTEGER, section TEXT NOT NULL, category TEXT "
                  "NOT NULL, quote TEXT NOT NULL, fix TEXT NOT NULL, why TEXT NOT NULL, resolved INTEGER NOT NULL DEFAULT 0, "
                  "created_at TEXT NOT NULL)")
        c.execute("INSERT INTO mistakes(section, category, quote, fix, why, created_at) VALUES('writing','grammar','a','b','c','t')")
    db.init_db(tmp_path)
    with db.using(tmp_path):
        assert db.query("SELECT quote, impact FROM mistakes") == [{"quote": "a", "impact": None}]


def test_old_results_get_their_real_grader_from_the_usage_log(tmp_path):
    db.init_db(tmp_path)
    with db.using(tmp_path):
        a1 = db.execute("INSERT INTO attempts(section, kind, status, result, created_at) VALUES('writing','w1','graded',?,?)",
                        (db.dumps({"overall": 8, "model": "claude-sonnet-5-5"}), "2026-12-22T01:11:42+00:00"))
        db.execute("INSERT INTO usage(provider, model, purpose, input_tokens, output_tokens, created_at) VALUES"
                   "('antigravity','antigravity (account default)','grade-writing',1,1,'2026-12-22T01:13:25+00:00')")
        a2 = db.execute("INSERT INTO attempts(section, kind, status, result, created_at) VALUES('writing','w1','graded',?,?)",
                        (db.dumps({"overall": 9, "model": "claude-opus-5-5"}), "2026-12-22T02:00:00+00:00"))
    db.init_db(tmp_path)  # the app starting again
    with db.using(tmp_path):
        r1 = db.query_one("SELECT result FROM attempts WHERE id=?", (a1,))["result"]
        r2 = db.query_one("SELECT result FROM attempts WHERE id=?", (a2,))["result"]
    assert r1["provider"] == "antigravity" and r1["model"] == "antigravity (account default)"
    assert "provider" not in r2 and r2["model"] == "claude-opus-5-5"  # no usage logged for it: left as it was


def test_unowned_computer_sign_ins_are_offered(monkeypatch):
    from app import profiles
    me = profiles.get("00000001")
    try:
        profiles.update("00000001", computer_login=False)  # the profile that had them was deleted, say
        health = client.get("/api/health").json()
        assert health["computer_login_free"] is True and health["computer_profile"] is None
    finally:
        profiles.update("00000001", computer_login=True)
        from app import config
        with profiles.use(me):
            config.update({"claude_auth": "auto"})
    assert client.get("/api/health").json()["computer_login_free"] is False
