"""End-to-end API flows with Claude mocked (no network, no cost)."""

import time

import pytest
from helpers import local_client

from app.llm import claude
from app.main import app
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
        mistakes=[Mistake(quote="has been broke", category="grammar", fix="has been broken", why="past participle")],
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


def test_security_headers():
    r = client.get("/")
    assert "script-src 'self'" in r.headers["content-security-policy"]
