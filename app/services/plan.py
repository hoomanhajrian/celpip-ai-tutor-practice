"""The study plan: full practice tests spread out until your CELPIP test date, and the background
"practice bank" that prepares the next tests ahead of time.

You give your test date and how many full tests a week you want. Each full test has the 20 scored
parts in official order: Listening Parts 1-6, Reading Parts 1-4, Writing Tasks 1-2 and Speaking
Tasks 1-8 (about 3 hours). Tests are spread evenly through each week, starting today. When there
is room, the day before the real test is left free.

In the database a test is a row of plan_tests, and plan_items.day holds the test number.

Before a test, "Start" writes all its parts first (prepare_test: a background job, PREPARE_WORKERS
parts at a time, in test order), so the test then runs part after part without waiting. During the
test, Writing and Speaking are graded in the background; scores stay hidden until every part is
submitted, then the test's page shows them together, like the real test's score report.

The filler thread generates the parts of the next PREPARE_AHEAD unfinished tests, one at a time and
in order, while the app is running and "bank_autofill" is on. It pauses when Claude reports a usage
or rate limit and tries again later.
"""

import contextvars
import logging
import math
import statistics
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta, timezone

from .. import config, db, profiles
from ..llm import auth, claude, claude_code
from ..specs import LISTENING_PARTS, READING_PARTS, SPEAKING_TASKS, WRITING_TASKS, section_of, spec_for
from . import generation, scoring

log = logging.getLogger("celpip.plan")

# One full test, in official order. The unscored Speaking practice task is left out.
FULL_TEST = [*LISTENING_PARTS, *READING_PARTS, *WRITING_TASKS, *(k for k in SPEAKING_TASKS if k != "s0")]
SECTION_ORDER = ["listening", "reading", "writing", "speaking"]
PREPARE_AHEAD = 2  # tests kept ready by the background preparation
PREPARE_WORKERS = 3  # parts written at the same time when a whole test is prepared
MAX_DAYS_AHEAD = 366
MAX_FAILURES = 3


# ---------------- making a plan ----------------

def schedule(today: date, test_date: date, per_week: int) -> list[date]:
    """The dates of the full practice tests: per_week tests in every 7 days from today, spread evenly."""
    if not 1 <= per_week <= 7:
        raise ValueError("Choose between 1 and 7 tests a week.")
    days = (test_date - today).days
    if days < 1:
        raise ValueError("Your test date must be after today.")
    if days > MAX_DAYS_AHEAD:
        raise ValueError("Choose a test date within the next year.")
    last = test_date - timedelta(days=2 if days >= 3 else 1)  # keep the day before the test free when there's room
    offsets = sorted({math.floor(i * 7 / per_week + 0.5) for i in range(per_week)})  # e.g. 3 a week: days 0, 2, 5
    out = []
    week = today
    while week <= last:
        out += [week + timedelta(days=o) for o in offsets if week + timedelta(days=o) <= last]
        week += timedelta(days=7)
    return out


def configured() -> bool:
    return bool(db.get_setting("plan_test_date"))


TARGET_LEVELS = range(4, 13)  # CLB 4 to 12


def recent_levels() -> dict[str, float | None]:
    """Each skill's average over its last 5 graded answers (None if there are none yet)."""
    out = {}
    for section in SECTION_ORDER:
        rows = db.query("SELECT overall FROM attempts WHERE section=? AND status='graded' AND overall IS NOT NULL "
                        "ORDER BY id DESC LIMIT 5", (section,))
        out[section] = round(statistics.fmean(r["overall"] for r in rows), 1) if rows else None
    return out


def advice(target: int, test_date: date, today: date | None = None) -> dict:
    """A suggested number of full tests a week, from the gap between your weakest skill and your target and the
    time left. A rule of thumb (roughly one level per two to three weeks of steady practice), not a prediction."""
    today = today or date.today()
    weeks = max(1.0, (test_date - today).days / 7)
    levels = recent_levels()
    known = {s: v for s, v in levels.items() if v is not None}
    names = {"listening": "Listening", "reading": "Reading", "writing": "Writing", "speaking": "Speaking"}
    if not known:
        return {"suggested_per_week": 3, "levels": levels, "gap": None,
                "text": "Take your first full test to see where you stand. Three tests a week is a good start; "
                        "you can change it any time."}
    weakest = min(known, key=known.get)
    gap = round(target - known[weakest], 1)
    untried = [names[s] for s, v in levels.items() if v is None]
    later = f" No {', '.join(untried)} results yet: your first test will show those." if untried else ""
    if gap <= 0:
        return {"suggested_per_week": 2, "levels": levels, "gap": gap,
                "text": f"Your recent levels already reach {target} in every skill you've practised. Two tests a "
                        f"week keeps you sharp.{later}"}
    # About 2.5 weeks per level at three tests a week; less time left means more tests a week (2 to 6).
    pace = 3 * gap * 2.5 / weeks
    suggested = max(2, min(6, math.ceil(pace)))
    text = (f"Your weakest skill is {names[weakest]} (about level {known[weakest]:g}), {gap:g} below your target "
            f"of {target}. With {weeks:.0f} week{'s' if round(weeks) != 1 else ''} left, about {suggested} tests "
            f"a week is a good pace.")
    if pace > 6:
        text += f" That's a big step for the time left: also practise {names[weakest]} between tests."
    return {"suggested_per_week": suggested, "levels": levels, "gap": gap, "text": text + later}


_UNTRIED = "NOT EXISTS (SELECT 1 FROM attempts a WHERE a.task_id = t.id)"
SPARE_KEY = "plan_spare_tasks"  # parts a cancelled plan prepared but you never tried, kept for the next plan


def create_plan(test_date: date, per_week: int, today: date | None = None) -> None:
    """Replace the plan. Parts the old plan (or a cancelled one) prepared but you never tried are reused, so
    no AI work is lost."""
    dates = schedule(today or date.today(), test_date, per_week)
    spare: dict[str, list[int]] = {}
    for r in db.query(f"SELECT t.id, t.kind FROM plan_items p JOIN tasks t ON t.id = p.task_id WHERE t.status='ready' "
                      f"AND {_UNTRIED} ORDER BY p.day, p.slot"):
        spare.setdefault(r["kind"], []).append(r["id"])
    kept = [int(i) for i in db.get_setting(SPARE_KEY) or [] if str(i).isdigit()]
    if kept:
        marks = ",".join("?" * len(kept))
        for r in db.query(f"SELECT t.id, t.kind FROM tasks t WHERE t.id IN ({marks}) AND t.status='ready' AND {_UNTRIED} "
                          "ORDER BY t.id", kept):
            if r["id"] not in spare.get(r["kind"], []):
                spare.setdefault(r["kind"], []).append(r["id"])
    rows = []
    for n, _ in enumerate(dates, 1):
        for slot, kind in enumerate(FULL_TEST):
            rows.append((n, slot, kind, spare[kind].pop(0) if spare.get(kind) else None))
    with db.connect() as c:
        c.execute("DELETE FROM plan_items")
        c.execute("DELETE FROM plan_tests")
        c.executemany("INSERT INTO plan_tests(n, date) VALUES(?,?)", [(n, d.isoformat()) for n, d in enumerate(dates, 1)])
        c.executemany("INSERT INTO plan_items(day, slot, kind, task_id) VALUES(?,?,?,?)", rows)
    db.set_setting("plan_test_date", test_date.isoformat())
    db.set_setting("plan_per_week", per_week)
    db.set_setting("plan_started", db.now())
    db.set_setting(SPARE_KEY, None)


def clear_plan() -> None:
    """Cancel the plan: back to the set-up form, and background preparation stops. Tasks and attempts stay
    in the section pages and History. Parts it prepared (or is writing) that you never tried are kept for
    your next plan. Only the full tests' score reports go, as they are built from the plan."""
    spare = [r["id"] for r in db.query(
        f"SELECT t.id FROM plan_items p JOIN tasks t ON t.id = p.task_id WHERE t.status IN ('ready', 'generating') "
        f"AND {_UNTRIED} ORDER BY p.day, p.slot")]
    with db.connect() as c:
        c.execute("DELETE FROM plan_items")
        c.execute("DELETE FROM plan_tests")
    for key in ("plan_test_date", "plan_per_week", "plan_started"):
        db.set_setting(key, None)
    db.set_setting(SPARE_KEY, sorted(set(spare) | set(db.get_setting(SPARE_KEY) or [])) or None)


# ---------------- reading the plan ----------------

def items(test: int | None = None) -> list[dict]:
    """Plan parts with their task and its latest attempt. An attempt whose grading failed still counts as
    taken: the answer is kept, and its grading can be retried."""
    rows = db.query(
        "SELECT p.id, p.day test, p.slot, p.kind, p.task_id, p.failures, t.status task_status, t.title, "
        "a.id attempt_id, a.status attempt_status, a.error attempt_error, a.overall level, "
        "json_extract(a.result, '$.correct') correct, json_extract(a.result, '$.total') total "
        "FROM plan_items p LEFT JOIN tasks t ON t.id = p.task_id "
        "LEFT JOIN attempts a ON a.id = (SELECT MAX(b.id) FROM attempts b WHERE b.task_id = p.task_id) "
        "WHERE ? IS NULL OR p.day = ? ORDER BY p.day, p.slot",
        (test, test),
    )
    for r in rows:
        r["section"] = section_of(r["kind"])
        r["name"] = spec_for(r["kind"])["name"]
        r["submitted"] = r["attempt_id"] is not None
        r["done"] = r["attempt_status"] == "graded"
        r["grading_failed"] = r["attempt_status"] == "failed"
        # Nothing to grade (no speech in the recording): the part has to be taken again.
        r["retake"] = r["grading_failed"] and "no speech" in (r["attempt_error"] or "").lower()
        r["level"] = int(r["level"]) if r["done"] and r["level"] is not None else None
        if r["task_id"] is None:
            r["task_status"] = None
    return rows


def _section_results(parts: list[dict]) -> dict:
    """Per-section score for one test. Like the real test, scores show only once the whole test has been
    taken (and each section's parts are graded), not between sections."""
    whole_test_taken = bool(parts) and all(i["submitted"] for i in parts)
    out = {}
    for section in SECTION_ORDER:
        its = [i for i in parts if i["section"] == section]
        graded = [i for i in its if i["done"]]
        res = {"parts": len(its), "submitted": sum(i["submitted"] for i in its), "graded": len(graded),
               "failed": sum(i["grading_failed"] for i in its), "level": None, "label": None}
        if whole_test_taken and its and len(graded) == len(its):
            if section in ("listening", "reading"):
                correct, total = sum(i["correct"] or 0 for i in its), sum(i["total"] or 0 for i in its)
                lvl = scoring.objective_level(section, correct, total)
                res.update(level=lvl["level"], label=lvl["label"], correct=correct, total=total, approximate=True)
            else:
                lvl = scoring.round_half_up(statistics.fmean(i["level"] or 0 for i in its))
                res.update(level=lvl, label=str(lvl))
        out[section] = res
    return out


def _test_summary(n: int, day: str, parts: list[dict], today: date) -> dict:
    submitted = sum(i["submitted"] for i in parts)
    graded = sum(i["done"] for i in parts)
    if graded == len(parts):
        status = "done"
    elif submitted == len(parts):
        status = "grading"
    else:
        status = "in_progress" if submitted else "not_started"
    return {
        "n": n, "date": day, "status": status, "parts": len(parts), "submitted": submitted, "graded": graded,
        "failed": sum(i["grading_failed"] for i in parts),
        "ready": sum(i["task_status"] == "ready" for i in parts),
        "overdue": status in ("not_started", "in_progress") and day < today.isoformat(),
        "sections": _section_results(parts),
    }


def _tests(today: date) -> list[dict]:
    rows = items()
    by_test: dict[int, list[dict]] = {}
    for r in rows:
        by_test.setdefault(r["test"], []).append(r)
    return [_test_summary(t["n"], t["date"], by_test.get(t["n"], []), today)
            for t in db.query("SELECT n, date FROM plan_tests ORDER BY n")]


def detail(n: int, today: date | None = None) -> dict:
    row = db.query_one("SELECT n, date FROM plan_tests WHERE n=?", (n,))
    if not row:
        raise KeyError(n)
    parts = items(n)
    summary = _test_summary(n, row["date"], parts, today or date.today())
    if summary["status"] in ("not_started", "in_progress"):
        for i in parts:  # no scores between parts, like the real test
            i.update(level=None, correct=None, total=None)
    return {**summary, "items": parts, "preparing": preparing(n),
            "total_tests": db.query_one("SELECT COUNT(*) n FROM plan_tests")["n"], "target": config.get("target_level")}


def overview(today: date | None = None) -> dict:
    today = today or date.today()
    bank = {"autofill": bool(config.get("bank_autofill")), "ahead": PREPARE_AHEAD, **filler_state()}
    if not configured():
        old = db.query_one("SELECT COUNT(*) n FROM plan_items")["n"] > 0  # a 30-day plan from an earlier version
        return {"configured": False, "today": today.isoformat(), "old_plan": old, "bank": bank}
    tests = _tests(today)
    unfinished = [t for t in tests if t["status"] in ("not_started", "in_progress")]
    upcoming = unfinished[:PREPARE_AHEAD]
    test_date = date.fromisoformat(db.get_setting("plan_test_date"))
    bank.update(tests=[{"n": t["n"], "ready": t["ready"], "parts": t["parts"]} for t in upcoming],
                ready=sum(t["ready"] for t in upcoming), total=sum(t["parts"] for t in upcoming))
    return {
        "configured": True,
        "today": today.isoformat(),
        "test_date": test_date.isoformat(),
        "per_week": db.get_setting("plan_per_week"),
        "days_left": (test_date - today).days,
        "started": db.get_setting("plan_started"),
        "tests": tests,
        "next_test": unfinished[0]["n"] if unfinished else None,
        "tests_done": sum(t["status"] in ("done", "grading") for t in tests),
        "total_tests": len(tests),
        "parts_per_test": len(FULL_TEST),
        "target": config.get("target_level"),
        "bank": bank,
    }


# ---------------- preparing a single item ----------------

def _assign_new_task(item_id: int, kind: str) -> int:
    task_id = generation.create_placeholder(kind)
    db.execute("UPDATE plan_items SET task_id=? WHERE id=?", (task_id, item_id))
    return task_id


def _drop_failed(item_id: int, task_id: int, count_failure: bool = True) -> None:
    """Unlink a failed task from its plan slot (and delete it, so it doesn't clutter the task lists)."""
    db.execute("UPDATE plan_items SET task_id=NULL, failures=failures+? WHERE id=?", (1 if count_failure else 0, item_id))
    db.execute("DELETE FROM tasks WHERE id=? AND status='failed' "
               "AND NOT EXISTS (SELECT 1 FROM attempts WHERE task_id=?)", (task_id, task_id))


_claim_lock = threading.Lock()


def _claim(item_id: int) -> int | None:
    """Give a plan part a new task to write, unless it's ready or being written already (by the filler, a
    test's preparation or a click). Returns the new task's id, or None."""
    with _claim_lock:
        item = db.query_one("SELECT p.kind, p.task_id, t.status FROM plan_items p LEFT JOIN tasks t ON t.id=p.task_id "
                            "WHERE p.id=?", (item_id,))
        if not item or item["status"] in ("ready", "generating"):
            return None
        if item["task_id"]:
            _drop_failed(item_id, item["task_id"], count_failure=False)
        return _assign_new_task(item_id, item["kind"])


def prepare_item(item_id: int) -> dict:
    """For "Prepare now" and the test runner: returns {task_id} if ready, else starts a job and returns {task_id, job_id}."""
    from . import jobs

    item = db.query_one("SELECT p.*, t.status task_status FROM plan_items p LEFT JOIN tasks t ON t.id=p.task_id "
                        "WHERE p.id=?", (item_id,))
    if not item:
        raise KeyError(item_id)
    if item["task_status"] == "ready":
        return {"task_id": item["task_id"]}
    if item["task_status"] == "generating":  # already being prepared (by the filler or an earlier click)
        return {"task_id": item["task_id"], "busy": True}
    task_id = _claim(item_id)
    if task_id is None:  # claimed by someone else just now
        fresh = db.query_one("SELECT task_id FROM plan_items WHERE id=?", (item_id,))
        return {"task_id": fresh["task_id"], "busy": True}
    job_id = jobs.start(f"generate-{item['kind']}", generation.run_generation, item["kind"], task_id)
    return {"task_id": task_id, "job_id": job_id}


# ---------------- preparing a whole test ----------------

_preparing: dict[tuple[str | None, int], str] = {}  # (profile id, test number) -> job id


def _profile_key(n: int) -> tuple[str | None, int]:
    p = profiles.current()
    return (p["id"] if p else None, n)


def preparing(n: int) -> dict | None:
    """The state of test n's preparation, if one was started since the app started."""
    from . import jobs

    job_id = _preparing.get(_profile_key(n))
    job = jobs.get(job_id) if job_id else None
    if not job:
        return None
    return {"job_id": job_id, "status": job["status"], "progress": job["progress"], "message": job["message"],
            "error": job.get("error")}


def prepare_test(n: int) -> dict:
    """Write every part of test n that isn't ready yet, as one background job. Returns its job id (the
    running one, if it's already being prepared)."""
    from . import jobs

    if not db.query_one("SELECT 1 FROM plan_tests WHERE n=?", (n,)):
        raise KeyError(n)
    key = _profile_key(n)
    with _lock:
        current = preparing(n)
        if current and current["status"] == "running":
            return {"job_id": current["job_id"]}
        job_id = jobs.start(f"prepare-test-{n}", _prepare_test, n)
        _preparing[key] = job_id
    return {"job_id": job_id}


class _Quiet:
    def progress(self, fraction: float, message: str) -> None:  # parts report together, not one by one
        pass


def _wait_ready(item_id: int, stop: threading.Event, timeout: float = 20 * 60) -> None:
    end = time.monotonic() + timeout
    while not stop.is_set() and time.monotonic() < end:
        row = db.query_one("SELECT t.status FROM plan_items p LEFT JOIN tasks t ON t.id=p.task_id WHERE p.id=?", (item_id,))
        if not row or row["status"] != "generating":
            return
        time.sleep(2)


def _prepare_test(job, n: int) -> dict:
    parts = items(n)
    total = len(parts)
    todo = [i for i in parts if i["task_status"] != "ready"]
    stop = threading.Event()
    problems: list[str] = []

    def ready_count() -> int:
        return sum(i["task_status"] == "ready" for i in items(n))

    def one(item: dict) -> None:
        name = spec_for(item["kind"])["name"]
        for attempt in range(2):  # one retry: a set that fails its quality checks usually passes the next time
            if stop.is_set():
                return
            task_id = _claim(item["id"])
            if task_id is None:  # ready, or being written elsewhere: wait for that one
                _wait_ready(item["id"], stop)
                return
            try:
                generation.run_generation(_Quiet(), item["kind"], task_id)
                return
            except db.ProfileGone:
                stop.set()
                return
            except Exception as e:  # noqa: BLE001 - reported below
                msg = str(e)
                pause = _pause_for(msg)
                _drop_failed(item["id"], task_id, count_failure=not pause)
                if pause:  # usage limit, not signed in...: stop, the other parts would fail the same way
                    problems.append(msg)
                    stop.set()
                    return
                if attempt == 1:
                    problems.append(f"{name}: {msg}")

    job.progress(ready_count() / total, f"{ready_count()} of {total} parts ready. Writing the rest…")
    with ThreadPoolExecutor(max_workers=PREPARE_WORKERS) as pool:
        # In test order, so the first parts are ready first.
        futures = [pool.submit(contextvars.copy_context().run, one, i) for i in todo]
        for _f in as_completed(futures):
            ready = ready_count()
            job.progress(ready / total, f"{ready} of {total} parts ready" + ("…" if ready < total else "."))
    ready = ready_count()
    if ready < total:
        raise RuntimeError(problems[0] if problems else f"{total - ready} part(s) couldn't be written. Try again.")
    return {"ready": ready, "total": total}


def retry_grading(n: int) -> list[str]:
    """Grade again the parts of test n whose grading failed (for example after a usage limit or a restart)."""
    from . import grading

    return [grading.restart(i["attempt_id"]) for i in items(n) if i["grading_failed"] and not i["retake"]]


# ---------------- background filler ----------------
# One thread prepares parts for the profile that used the app most recently, with that profile's
# Claude account. Pauses (usage limits etc.) are remembered per profile.

_thread: threading.Thread | None = None
_states: dict[str | None, dict] = {}
_lock = threading.Lock()
_wake = threading.Event()


def _state(profile_id: str | None = None) -> dict:
    if profile_id is None:
        p = profiles.current()
        profile_id = p["id"] if p else None
    return _states.setdefault(profile_id, {"item_id": None, "current": None, "message": None,
                                           "paused_until": None, "pause_reason": None, "last_error": None})


def filler_state() -> dict:
    st = _state()
    paused = st["paused_until"]
    return {
        "running": _thread is not None and _thread.is_alive(),
        "current": st["current"],
        "message": st["message"],
        "paused_until": paused.isoformat() if paused else None,
        "pause_reason": st["pause_reason"],
        "last_error": st["last_error"],
    }


def start_filler() -> None:
    global _thread
    with _lock:
        if _thread and _thread.is_alive():
            return
        _thread = threading.Thread(target=_loop, name="plan-filler", daemon=True)
        _thread.start()


def wake() -> None:
    """Re-check now (e.g. the user just turned autofill on)."""
    st = _state()
    st["paused_until"] = None
    st["pause_reason"] = None
    _wake.set()


def _sleep(seconds: float) -> None:
    _wake.wait(seconds)
    _wake.clear()


def _claude_ready() -> bool:
    if claude.backend() == "claude_code":
        return claude_code.status()["ready"]
    return auth.resolve()["method"] != "none"


def _next_item() -> dict | None:
    """The first part still to prepare in the next PREPARE_AHEAD tests that aren't fully taken yet."""
    if not configured():
        return None
    return db.query_one(
        "SELECT p.id, p.day, p.kind, p.task_id, t.status task_status FROM plan_items p "
        "LEFT JOIN tasks t ON t.id=p.task_id "
        "WHERE p.day IN (SELECT DISTINCT q.day FROM plan_items q WHERE NOT EXISTS "
        "  (SELECT 1 FROM attempts a WHERE a.task_id = q.task_id AND a.status != 'failed') ORDER BY q.day LIMIT ?) "
        "AND (p.task_id IS NULL OR t.status IS NULL OR t.status='failed') AND p.failures < ? "
        "ORDER BY p.day, p.slot LIMIT 1", (PREPARE_AHEAD, MAX_FAILURES))


def _pause_for(error: str) -> int | None:
    e = error.lower()
    if "usage limit" in e:
        return 30 * 60
    if "rate limit" in e or "overloaded" in e:
        return 5 * 60
    if "credit" in e or "isn't signed in" in e or "not connected" in e or "isn't ready" in e:
        return 60 * 60
    return None


class _Progress:
    def __init__(self, label: str, state: dict | None = None):
        self.label = label
        self.state = state if state is not None else _state()

    def progress(self, fraction: float, message: str) -> None:
        self.state["message"] = message


def _step() -> float:
    """Prepare one part for the current profile. Returns how long to wait before the next step."""
    st = _state()
    if not config.get("bank_autofill"):
        st["current"] = st["message"] = None
        return 60
    paused = st["paused_until"]
    if paused and datetime.now(timezone.utc) < paused:
        return min(300, (paused - datetime.now(timezone.utc)).total_seconds())
    st["paused_until"] = st["pause_reason"] = None
    if not _claude_ready():
        st["pause_reason"] = "Claude isn't connected yet."
        return 300
    item = _next_item()
    if not item:
        st["current"] = st["message"] = None
        return 600
    task_id = _claim(item["id"])  # also clears a part interrupted by a restart
    if task_id is None:  # a test's preparation took it just now
        return 5
    label = f"Test {item['day']} · {spec_for(item['kind'])['name']}"
    st.update(item_id=item["id"], current=label, message="Starting…")
    try:
        generation.run_generation(_Progress(label, st), item["kind"], task_id)
        st["last_error"] = None
    except db.ProfileGone:
        return 10  # the profile was deleted meanwhile
    except Exception as e:  # noqa: BLE001 - keep the filler alive
        msg = str(e)
        st["last_error"] = f"{label}: {msg}"
        log.warning("Plan filler: %s failed: %s", label, msg)
        wait = _pause_for(msg)
        # A usage limit or connection problem isn't the task's fault, so it doesn't count as a failure.
        _drop_failed(item["id"], task_id, count_failure=not wait)
        if wait:
            st["paused_until"] = datetime.now(timezone.utc) + timedelta(seconds=wait)
            st["pause_reason"] = msg
        else:
            return 60
    finally:
        st.update(item_id=None, current=None, message=None)
    return 10  # be gentle with the plan's usage limits


def _loop() -> None:
    log.info("Plan filler started")
    while True:
        try:
            profile = profiles.last_active()
            if profile is None:
                wait = 60
            else:
                with profiles.use(profile):
                    wait = _step()
            _sleep(wait)
        except Exception:  # noqa: BLE001
            log.exception("Plan filler error")
            time.sleep(60)
