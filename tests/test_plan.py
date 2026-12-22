"""Study plan: the schedule up to the test date, full tests, scores, and the background filler (Claude mocked)."""

from datetime import date, datetime, timedelta, timezone

import pytest

from app import config, db, profiles, prompts
from app.llm import claude
from app.services import generation, plan
from app.specs import section_of

MONDAY = date(2027, 1, 4)


def _clear():
    plan.clear_plan()
    db.set_setting(plan.SPARE_KEY, None)  # no parts kept over from another test


@pytest.fixture
def fresh_plan():
    _clear()
    yield
    _clear()
    config.update({"bank_autofill": False})
    plan._states.clear()


def _fake_generate(fail_with=None):
    def run_generation(job, kind, task_id):
        if fail_with:
            db.execute("UPDATE tasks SET status='failed', error=? WHERE id=?", (fail_with, task_id))
            raise claude.LLMError(fail_with)
        job.progress(0.5, "working")
        db.execute("UPDATE tasks SET status='ready', title=? WHERE id=?", (f"Fake {kind}", task_id))
        return {"task_id": task_id}
    return run_generation


def _ready_task(kind):
    return db.execute("INSERT INTO tasks(section, kind, title, payload, status, created_at) VALUES(?,?,?,?,?,?)",
                      (section_of(kind), kind, f"Ready {kind}", "{}", "ready", db.now()))


def _attempt(task_id, kind, status="graded", overall=None, correct=None, total=None):
    result = db.dumps({"correct": correct, "total": total}) if total is not None else None
    db.execute("INSERT INTO attempts(task_id, section, kind, response, result, overall, status, created_at) "
               "VALUES(?,?,?,?,?,?,?,?)", (task_id, section_of(kind), kind, "x", result, overall, status, db.now()))


def _fill_test(n):
    """Give every part of test n a ready task; returns the plan items."""
    for it in plan.items(n):
        db.execute("UPDATE plan_items SET task_id=? WHERE id=?", (_ready_task(it["kind"]), it["id"]))
    return plan.items(n)


def test_a_full_test_has_every_scored_part_in_official_order():
    assert len(plan.FULL_TEST) == 20
    assert [section_of(k) for k in plan.FULL_TEST] == ["listening"] * 6 + ["reading"] * 4 + ["writing"] * 2 + ["speaking"] * 8
    assert "s0" not in plan.FULL_TEST


def test_schedule_spreads_tests_through_each_week():
    dates = plan.schedule(MONDAY, MONDAY + timedelta(days=28), 3)
    assert len(dates) == 12
    assert dates[:3] == [MONDAY, MONDAY + timedelta(days=2), MONDAY + timedelta(days=5)]  # Mon, Wed, Sat
    assert dates[-1] == MONDAY + timedelta(days=26)  # the day before the test is left free
    assert plan.schedule(MONDAY, MONDAY + timedelta(days=14), 7) == [MONDAY + timedelta(days=i) for i in range(13)]
    assert plan.schedule(MONDAY, MONDAY + timedelta(days=60), 1)[:2] == [MONDAY, MONDAY + timedelta(days=7)]
    # Short notice: there is always at least one test, and only the test day itself is excluded.
    assert plan.schedule(MONDAY, MONDAY + timedelta(days=1), 3) == [MONDAY]
    assert plan.schedule(MONDAY, MONDAY + timedelta(days=2), 7) == [MONDAY, MONDAY + timedelta(days=1)]


@pytest.mark.parametrize("days, per_week", [(0, 3), (-5, 3), (400, 3), (30, 0), (30, 8)])
def test_schedule_rejects_bad_input(days, per_week):
    with pytest.raises(ValueError):
        plan.schedule(MONDAY, MONDAY + timedelta(days=days), per_week)


def test_new_plan_reuses_parts_the_old_plan_prepared(fresh_plan):
    # An old 30-day plan with two prepared parts: one tried already, one not.
    tried, untried = _ready_task("w1"), _ready_task("w1")
    _attempt(tried, "w1", overall=8)
    db.execute("INSERT INTO plan_items(day, slot, kind, task_id) VALUES(1, 0, 'w1', ?), (1, 1, 'w1', ?)", (tried, untried))
    assert plan.overview()["configured"] is False and plan.overview()["old_plan"] is True
    plan.create_plan(MONDAY + timedelta(days=28), 2, today=MONDAY)
    ov = plan.overview(today=MONDAY)
    assert ov["configured"] and ov["total_tests"] == 8 and ov["next_test"] == 1 and ov["days_left"] == 28
    first = plan.items(1)
    assert len(first) == 20
    w1 = next(i for i in first if i["kind"] == "w1")
    assert w1["task_id"] == untried and w1["task_status"] == "ready"
    assert all(i["task_id"] is None for i in plan.items(2))


def test_test_status_and_section_scores(fresh_plan):
    plan.create_plan(MONDAY + timedelta(days=28), 3, today=MONDAY)
    parts = _fill_test(1)
    t = plan.detail(1, today=MONDAY)
    assert t["status"] == "not_started" and t["ready"] == 20 and t["overdue"] is False
    assert plan.detail(1, today=MONDAY + timedelta(days=1))["overdue"] is True

    for it in parts:
        if it["section"] in ("listening", "reading"):
            _attempt(it["task_id"], it["kind"], overall=9, correct=7, total=8)
        elif it["section"] == "writing":
            _attempt(it["task_id"], it["kind"], overall={"w1": 9, "w2": 10}[it["kind"]])
        else:
            _attempt(it["task_id"], it["kind"], status="pending")
    t = plan.detail(1, today=MONDAY)
    assert t["status"] == "grading" and t["submitted"] == 20 and t["graded"] == 12
    s = t["sections"]
    assert s["listening"]["correct"] == 42 and s["listening"]["total"] == 48 and s["listening"]["level"] is not None
    assert s["writing"]["level"] == 10  # 9.5 rounds up
    assert s["speaking"]["level"] is None and s["speaking"]["submitted"] == 8
    ov = plan.overview(today=MONDAY)
    assert ov["next_test"] == 2 and ov["tests_done"] == 1

    # Grading finishes: the test is done and Speaking gets its level.
    db.execute("UPDATE attempts SET status='graded', overall=8 WHERE status='pending'")
    t = plan.detail(1, today=MONDAY)
    assert t["status"] == "done" and t["sections"]["speaking"]["level"] == 8


def test_no_scores_until_the_whole_test_is_taken(fresh_plan):
    """Like the real test: finishing Listening doesn't show its level; the scores come together at the end."""
    plan.create_plan(MONDAY + timedelta(days=28), 3, today=MONDAY)
    parts = _fill_test(1)
    for it in parts[:10]:  # Listening and Reading taken
        _attempt(it["task_id"], it["kind"], overall=9, correct=7, total=8)
    t = plan.detail(1, today=MONDAY)
    assert t["status"] == "in_progress" and t["sections"]["listening"]["level"] is None
    assert all(i["level"] is None and i["correct"] is None for i in t["items"])  # not even per part
    assert plan.overview(today=MONDAY)["tests"][0]["sections"]["reading"]["level"] is None
    for it in parts[10:]:
        _attempt(it["task_id"], it["kind"], overall=8)
    t = plan.detail(1, today=MONDAY)
    assert t["status"] == "done" and t["sections"]["listening"]["level"] is not None
    assert t["items"][0]["correct"] == 7


def test_failed_grading_keeps_the_answer_and_can_be_retried(fresh_plan, monkeypatch):
    from app.services import grading

    plan.create_plan(MONDAY + timedelta(days=10), 1, today=MONDAY)
    parts = _fill_test(1)
    w1 = next(i for i in parts if i["kind"] == "w1")
    s1 = next(i for i in parts if i["kind"] == "s1")
    _attempt(w1["task_id"], "w1", status="failed")
    _attempt(s1["task_id"], "s1", status="failed")
    db.execute("UPDATE attempts SET error='No speech was detected in your recording.' WHERE task_id=?", (s1["task_id"],))
    items = {i["kind"]: i for i in plan.items(1)}
    assert items["w1"]["submitted"] and items["w1"]["grading_failed"] and not items["w1"]["retake"]
    assert items["s1"]["retake"]  # nothing to grade: take it again
    assert plan.detail(1, today=MONDAY)["failed"] == 2
    restarted = []
    monkeypatch.setattr(grading, "restart", lambda attempt_id: restarted.append(attempt_id) or "job")
    assert plan.retry_grading(1) == ["job"] and restarted == [items["w1"]["attempt_id"]]


def test_preparing_a_whole_test_writes_every_part_a_few_at_a_time(fresh_plan, monkeypatch):
    import threading
    import time as _time

    running, peak, lock, r2_tries = [0], [0], threading.Lock(), []

    def run_generation(job, kind, task_id):
        with lock:
            running[0] += 1
            peak[0] = max(peak[0], running[0])
        _time.sleep(0.05)
        if kind == "r2" and not r2_tries:
            r2_tries.append(1)
            db.execute("UPDATE tasks SET status='failed', error='quality' WHERE id=?", (task_id,))
            with lock:
                running[0] -= 1
            raise claude.LLMError("The generated set failed quality checks.")  # retried once
        db.execute("UPDATE tasks SET status='ready', title=? WHERE id=?", (f"Fake {kind}", task_id))
        with lock:
            running[0] -= 1
        return {"task_id": task_id}

    monkeypatch.setattr(generation, "run_generation", run_generation)
    plan.create_plan(MONDAY + timedelta(days=28), 3, today=MONDAY)
    already = plan.items(1)[3]
    db.execute("UPDATE plan_items SET task_id=? WHERE id=?", (_ready_task(already["kind"]), already["id"]))

    class Job:
        def __init__(self):
            self.updates = []

        def progress(self, fraction, message):
            self.updates.append((fraction, message))

    job = Job()
    out = plan._prepare_test(job, 1)
    assert out == {"ready": 20, "total": 20}
    assert all(i["task_status"] == "ready" for i in plan.items(1))
    assert 1 < peak[0] <= plan.PREPARE_WORKERS  # several at once, never more than the limit
    assert job.updates[-1] == (1.0, "20 of 20 parts ready.")
    assert all(i["task_id"] is None for i in plan.items(2))  # only the test being prepared


def test_preparing_stops_at_a_usage_limit(fresh_plan, monkeypatch):
    monkeypatch.setattr(generation, "run_generation", _fake_generate(
        "Your Claude plan's usage limit has been reached (resets 3pm)."))
    plan.create_plan(MONDAY + timedelta(days=28), 3, today=MONDAY)

    class Job:
        def progress(self, fraction, message):
            pass

    with pytest.raises(RuntimeError, match="usage limit"):
        plan._prepare_test(Job(), 1)
    assert db.query_one("SELECT MAX(failures) n FROM plan_items")["n"] == 0  # not the parts' fault


def test_filler_prepares_only_the_next_two_tests(fresh_plan, monkeypatch):
    monkeypatch.setattr(generation, "run_generation", _fake_generate())
    plan.create_plan(MONDAY + timedelta(days=28), 3, today=MONDAY)
    item = plan._next_item()
    assert item["day"] == 1 and item["kind"] == "l1"
    task_id = plan._assign_new_task(item["id"], item["kind"])
    generation.run_generation(plan._Progress("x"), item["kind"], task_id)
    assert plan._next_item()["kind"] == "l2"

    _fill_test(1)
    _fill_test(2)
    assert plan._next_item() is None  # tests 1 and 2 are ready; test 3 waits
    assert plan.overview(today=MONDAY)["bank"]["ready"] == 40
    for it in plan.items(1):
        _attempt(it["task_id"], it["kind"], status="pending")
    nxt = plan._next_item()  # test 1 taken, so test 3 is now among the next two
    assert nxt["day"] == 3 and nxt["kind"] == "l1"


def test_cancelling_keeps_your_work_and_the_parts_for_the_next_plan(fresh_plan):
    plan.create_plan(MONDAY + timedelta(days=28), 2, today=MONDAY)
    first = _fill_test(1)
    tried = first[0]
    _attempt(tried["task_id"], tried["kind"], overall=None, correct=5, total=8)
    untried = {i["kind"]: i["task_id"] for i in first[1:]}

    plan.clear_plan()
    ov = plan.overview(today=MONDAY)
    assert ov["configured"] is False and ov["old_plan"] is False
    assert db.query_one("SELECT COUNT(*) n FROM plan_tests")["n"] == 0
    assert plan._next_item() is None  # background preparation has nothing to do
    # Your answer and every prepared task are still there.
    assert db.query_one("SELECT COUNT(*) n FROM attempts WHERE task_id=?", (tried["task_id"],))["n"] == 1
    assert db.query_one("SELECT COUNT(*) n FROM tasks WHERE id IN (%s)" % ",".join("?" * len(untried)),
                        list(untried.values()))["n"] == len(untried)

    # A new plan picks the untried parts up again; the part you took isn't reused.
    plan.create_plan(MONDAY + timedelta(days=21), 3, today=MONDAY)
    again = plan.items(1)
    assert again[0]["task_id"] != tried["task_id"]
    assert {i["task_id"] for i in again[1:]} == set(untried.values())
    assert db.get_setting(plan.SPARE_KEY) is None


def test_no_preparation_without_a_plan(fresh_plan):
    db.execute("INSERT INTO plan_items(day, slot, kind) VALUES(1, 0, 'w1')")  # an old 30-day plan
    assert plan._next_item() is None


def test_usage_limit_pauses_instead_of_failing(fresh_plan, monkeypatch):
    monkeypatch.setattr(plan, "_claude_ready", lambda: True)
    monkeypatch.setattr(generation, "run_generation", _fake_generate(
        "Your Claude plan's usage limit has been reached (resets 3pm)."))
    plan.create_plan(date.today() + timedelta(days=20), 2)
    config.update({"bank_autofill": True})
    failed_before = db.query_one("SELECT COUNT(*) n FROM tasks WHERE status='failed'")["n"]
    sleeps = []

    def fake_sleep(seconds):
        sleeps.append(seconds)
        if len(sleeps) > 1:
            raise SystemExit  # stop the loop after one round

    monkeypatch.setattr(plan, "_sleep", fake_sleep)
    profiles.mark_active("00000001")  # the filler works for the profile that used the app last
    with pytest.raises(SystemExit):
        plan._loop()
    with profiles.use(profiles.get("00000001")):
        st = plan.filler_state()
    assert "usage limit" in st["pause_reason"]
    assert datetime.fromisoformat(st["paused_until"]) > datetime.now(timezone.utc)
    first = db.query_one("SELECT * FROM plan_items ORDER BY day, slot LIMIT 1")
    assert first["task_id"] is None and first["failures"] == 0  # not counted against the task
    failed_after = db.query_one("SELECT COUNT(*) n FROM tasks WHERE status='failed'")["n"]
    assert failed_after == failed_before  # the placeholder task was cleaned up


def test_prepare_item_returns_ready_task_or_starts_job(fresh_plan, monkeypatch):
    plan.create_plan(date.today() + timedelta(days=20), 2)
    item = db.query_one("SELECT * FROM plan_items ORDER BY day, slot LIMIT 1")
    started = []
    from app.services import jobs
    monkeypatch.setattr(jobs, "start", lambda kind, fn, *args: started.append((kind, args)) or "job1")
    out = plan.prepare_item(item["id"])
    assert out["job_id"] == "job1" and started[0][1] == (item["kind"], out["task_id"])
    assert plan.prepare_item(item["id"]) == {"task_id": out["task_id"], "busy": True}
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
    assert c.get("/api/plan").json()["configured"] is False
    soon = (date.today() + timedelta(days=15)).isoformat()
    prev = c.post("/api/plan/preview", json={"test_date": soon, "per_week": 2}).json()
    assert prev["count"] >= 4 and prev["rest_day"] is True and prev["parts_per_test"] == 20
    assert c.get("/api/plan").json()["configured"] is False  # a preview saves nothing
    for bad in ({"test_date": date.today().isoformat(), "per_week": 2}, {"test_date": soon, "per_week": 9},
                {"test_date": "someday", "per_week": 2}):
        r = c.post("/api/plan/setup", json=bad)
        assert r.status_code == 400 and r.json()["detail"]
    body = c.post("/api/plan/setup", json={"test_date": soon, "per_week": 2}).json()
    assert body["configured"] and body["total_tests"] == prev["count"] and body["test_date"] == soon
    t = c.get("/api/plan/tests/1").json()
    assert len(t["items"]) == 20 and t["items"][0]["name"].startswith("Part 1")
    assert c.get("/api/plan/tests/999").status_code == 404
    bank = c.post("/api/plan/autofill", json={"on": False}).json()
    assert bank["autofill"] is False
    assert c.post("/api/plan/items/999999/prepare").status_code == 404
    assert c.post("/api/plan/reset").json()["configured"] is False


def _graded(section, level, n=5):
    kind = {"listening": "l1", "reading": "r1", "writing": "w1", "speaking": "s1"}[section]
    for _ in range(n):
        db.execute("INSERT INTO attempts(section, kind, overall, status, created_at) VALUES(?,?,?,?,?)",
                   (section, kind, level, "graded", db.now()))


def test_the_suggested_pace_follows_the_target_and_the_time_left(fresh_plan):
    db.execute("DELETE FROM attempts")
    first = plan.advice(9, MONDAY + timedelta(days=28), today=MONDAY)
    assert first["suggested_per_week"] == 3 and first["gap"] is None and "first full test" in first["text"]
    _graded("listening", 8)
    _graded("reading", 7)
    a = plan.advice(9, MONDAY + timedelta(days=28), today=MONDAY)  # Reading is 2 below the target, 4 weeks left
    assert a["gap"] == 2 and a["suggested_per_week"] == 4 and "Reading" in a["text"] and "Writing, Speaking" in a["text"]
    assert plan.advice(9, MONDAY + timedelta(days=70), today=MONDAY)["suggested_per_week"] == 2  # plenty of time
    rushed = plan.advice(10, MONDAY + timedelta(days=14), today=MONDAY)
    assert rushed["suggested_per_week"] == 6 and "big step" in rushed["text"]
    assert plan.advice(7, MONDAY + timedelta(days=28), today=MONDAY)["suggested_per_week"] == 2  # already there
    db.execute("DELETE FROM attempts")


def test_setting_up_a_plan_saves_the_target(fresh_plan):
    from helpers import local_client
    from app.main import app

    c = local_client(app)
    day = (date.today() + timedelta(days=30)).isoformat()
    preview = c.post("/api/plan/preview", json={"test_date": day, "per_week": 3, "target": 7}).json()
    assert "suggested_per_week" in preview["advice"]
    assert c.post("/api/plan/setup", json={"test_date": day, "per_week": 3, "target": 13}).status_code == 400
    try:
        assert c.post("/api/plan/setup", json={"test_date": day, "per_week": 3, "target": 7}).json()["target"] == 7
        assert config.get("target_level") == 7
    finally:
        config.update({"target_level": 9})
