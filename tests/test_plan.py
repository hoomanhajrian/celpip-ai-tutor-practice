"""30-day plan layout, progress tracking and the background filler (Claude mocked)."""

from collections import Counter
from datetime import datetime, timezone

import pytest

from app import config, db, prompts
from app.llm import claude
from app.services import generation, plan


@pytest.fixture
def fresh_plan():
    db.execute("DELETE FROM plan_items")
    db.set_setting("plan_started", None)
    yield
    db.execute("DELETE FROM plan_items")
    config.update({"bank_autofill": False})
    plan._filler.update(paused_until=None, pause_reason=None, last_error=None, item_id=None, current=None)


def test_plan_covers_a_month_evenly():
    kinds = Counter(k for d in range(1, plan.PLAN_DAYS + 1) for k in plan.day_kinds(d))
    assert sum(kinds.values()) == 150
    assert kinds["w1"] == kinds["w2"] == 15
    assert all(kinds[f"l{i}"] == 5 for i in range(1, 7))
    assert sorted(kinds[f"r{i}"] for i in range(1, 5)) == [7, 7, 8, 8]
    assert sorted(kinds[f"s{i}"] for i in range(1, 9)) == [7, 7, 7, 7, 8, 8, 8, 8]
    # Official test order inside each day: Listening, Reading, Writing, Speaking.
    assert [k[0] for k in plan.day_kinds(1)] == ["l", "r", "w", "s", "s"]


def test_overview_tracks_ready_and_done(fresh_plan):
    ov = plan.overview()
    assert len(ov["days"]) == 30 and ov["next_day"] == 1 and ov["bank"]["ready"] == 0
    day1 = ov["days"][0]["items"]
    # Make day 1 ready, and complete its writing task.
    for it in day1:
        tid = db.execute("INSERT INTO tasks(section, kind, title, payload, status, created_at) VALUES(?,?,?,?,?,?)",
                         (it["section"], it["kind"], "t", "{}", "ready", db.now()))
        db.execute("UPDATE plan_items SET task_id=? WHERE id=?", (tid, it["id"]))
    w = next(it for it in day1 if it["section"] == "writing")
    task_id = db.query_one("SELECT task_id FROM plan_items WHERE id=?", (w["id"],))["task_id"]
    db.execute("INSERT INTO attempts(task_id, section, kind, response, overall, status, created_at) VALUES(?,?,?,?,?,?,?)",
               (task_id, "writing", w["kind"], "x", 9, "graded", db.now()))
    ov = plan.overview()
    assert ov["bank"]["ready"] == 5 and ov["bank"]["days_ready_ahead"] == 1
    item = next(it for it in ov["days"][0]["items"] if it["id"] == w["id"])
    assert item["done"] and item["level"] == 9
    assert ov["next_day"] == 1 and not ov["days"][0]["done"]


def _fake_generate(fail_with=None):
    def run_generation(job, kind, task_id):
        if fail_with:
            db.execute("UPDATE tasks SET status='failed', error=? WHERE id=?", (fail_with, task_id))
            raise claude.LLMError(fail_with)
        job.progress(0.5, "working")
        db.execute("UPDATE tasks SET status='ready', title=? WHERE id=?", (f"Fake {kind}", task_id))
        return {"task_id": task_id}
    return run_generation


def test_filler_prepares_in_day_order(fresh_plan, monkeypatch):
    monkeypatch.setattr(generation, "run_generation", _fake_generate())
    monkeypatch.setattr(plan, "_claude_ready", lambda: True)
    plan.ensure_plan()
    for _ in range(6):  # one filler step at a time
        item = plan._next_item()
        task_id = plan._assign_new_task(item["id"], item["kind"])
        generation.run_generation(plan._Progress("x"), item["kind"], task_id)
    ov = plan.overview()
    assert ov["bank"]["ready"] == 6 and ov["bank"]["days_ready_ahead"] == 1
    assert ov["days"][1]["items"][0]["task_status"] == "ready" and ov["days"][1]["items"][1]["task_status"] is None


def test_usage_limit_pauses_instead_of_failing(fresh_plan, monkeypatch):
    monkeypatch.setattr(plan, "_claude_ready", lambda: True)
    monkeypatch.setattr(generation, "run_generation", _fake_generate(
        "Your Claude plan's usage limit has been reached (resets 3pm)."))
    config.update({"bank_autofill": True})
    failed_before = db.query_one("SELECT COUNT(*) n FROM tasks WHERE status='failed'")["n"]
    sleeps = []

    def fake_sleep(seconds):
        sleeps.append(seconds)
        if len(sleeps) > 1:
            raise SystemExit  # stop the loop after one round

    monkeypatch.setattr(plan, "_sleep", fake_sleep)
    with pytest.raises(SystemExit):
        plan._loop()
    st = plan.filler_state()
    assert "usage limit" in st["pause_reason"]
    assert datetime.fromisoformat(st["paused_until"]) > datetime.now(timezone.utc)
    first = db.query_one("SELECT * FROM plan_items ORDER BY day, slot LIMIT 1")
    assert first["task_id"] is None and first["failures"] == 0  # not counted against the task
    failed_after = db.query_one("SELECT COUNT(*) n FROM tasks WHERE status='failed'")["n"]
    assert failed_after == failed_before  # the placeholder task was cleaned up


def test_prepare_item_returns_ready_task_or_starts_job(fresh_plan, monkeypatch):
    plan.ensure_plan()
    item = db.query_one("SELECT * FROM plan_items ORDER BY day, slot LIMIT 1")
    started = []
    from app.services import jobs
    monkeypatch.setattr(jobs, "start", lambda kind, fn, *args: started.append((kind, args)) or "job1")
    out = plan.prepare_item(item["id"])
    assert out["job_id"] == "job1" and started[0][1] == (item["kind"], out["task_id"])
    db.execute("UPDATE tasks SET status='ready' WHERE id=?", (out["task_id"],))
    assert plan.prepare_item(item["id"]) == {"task_id": out["task_id"]}


def test_topics_rotate_through_least_used():
    used = {t: 1 for t in prompts.TOPIC_SEEDS}
    used.pop("a farmers' market")
    seed, text = prompts.topic_hint(["Old title"], used)
    assert seed == "a farmers' market" and "Old title" in text


def test_plan_api(fresh_plan):
    from helpers import local_client

    from app.main import app

    c = local_client(app)
    body = c.get("/api/plan").json()
    assert body["next_day"] == 1 and len(body["days"][0]["items"]) == 5
    bank = c.post("/api/plan/autofill", json={"on": False}).json()
    assert bank["autofill"] is False
    assert c.post("/api/plan/items/999999/prepare").status_code == 404
