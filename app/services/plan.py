"""The 30-day study plan and the background "practice bank" that prepares its tasks ahead of time.

Each day has 5 items in official test order: one Listening part, one Reading part, one Writing
task and two Speaking tasks. Over 30 days that is 30 Listening parts (5 of each), 30 Reading parts
(7-8 of each), 30 Writing tasks (15 emails, 15 surveys) and 60 Speaking tasks (7-8 of each).

The filler thread generates the plan's tasks one at a time, in day order, while the app is running
and "bank_autofill" is on. It pauses when Claude reports a usage or rate limit and tries again later.
"""

import logging
import threading
import time
from datetime import datetime, timedelta, timezone

from .. import config, db
from ..llm import auth, claude, claude_code
from ..specs import LISTENING_PARTS, READING_PARTS, SPEAKING_TASKS, WRITING_TASKS, section_of, spec_for
from . import generation

log = logging.getLogger("celpip.plan")

PLAN_DAYS = 30
SPEAKING_ORDER = [k for k in SPEAKING_TASKS if k != "s0"]  # s1..s8
READING_ORDER = list(READING_PARTS)
LISTENING_ORDER = list(LISTENING_PARTS)
WRITING_ORDER = list(WRITING_TASKS)
MAX_FAILURES = 3


def day_kinds(day: int) -> list[str]:
    """The 5 task kinds for a plan day (1-based), in official test order."""
    i = day - 1
    return [
        LISTENING_ORDER[i % len(LISTENING_ORDER)],
        READING_ORDER[i % len(READING_ORDER)],
        WRITING_ORDER[i % len(WRITING_ORDER)],
        SPEAKING_ORDER[(2 * i) % len(SPEAKING_ORDER)],
        SPEAKING_ORDER[(2 * i + 1) % len(SPEAKING_ORDER)],
    ]


def ensure_plan() -> None:
    if db.query_one("SELECT COUNT(*) n FROM plan_items")["n"]:
        return
    with db.connect() as c:
        for day in range(1, PLAN_DAYS + 1):
            for slot, kind in enumerate(day_kinds(day)):
                c.execute("INSERT OR IGNORE INTO plan_items(day, slot, kind) VALUES(?,?,?)", (day, slot, kind))
    if not db.get_setting("plan_started"):
        db.set_setting("plan_started", db.now())


def reset_plan() -> None:
    """Start a fresh 30-day plan. Old tasks and attempts stay in History."""
    db.execute("DELETE FROM plan_items")
    db.set_setting("plan_started", None)
    ensure_plan()


def items() -> list[dict]:
    ensure_plan()
    rows = db.query(
        "SELECT p.id, p.day, p.slot, p.kind, p.task_id, p.failures, t.status task_status, t.title, "
        "(SELECT a.id FROM attempts a WHERE a.task_id=p.task_id AND a.status='graded' ORDER BY a.id DESC LIMIT 1) attempt_id, "
        "(SELECT MAX(a.overall) FROM attempts a WHERE a.task_id=p.task_id AND a.status='graded') level "
        "FROM plan_items p LEFT JOIN tasks t ON t.id = p.task_id ORDER BY p.day, p.slot"
    )
    for r in rows:
        r["section"] = section_of(r["kind"])
        r["name"] = spec_for(r["kind"])["name"]
        r["done"] = r["attempt_id"] is not None
        r["level"] = int(r["level"]) if r["level"] is not None else None
        if r["task_id"] is None:
            r["task_status"] = None
    return rows


def overview() -> dict:
    rows = items()
    days = []
    for day in range(1, PLAN_DAYS + 1):
        its = [r for r in rows if r["day"] == day]
        days.append({"day": day, "items": its, "done": all(r["done"] for r in its),
                     "ready": all(r["task_status"] == "ready" for r in its)})
    next_day = next((d["day"] for d in days if not d["done"]), None)
    ready_ahead = 0
    for d in days:
        if next_day is None or d["day"] < next_day:
            continue
        if not d["ready"]:
            break
        ready_ahead += 1
    total = len(rows)
    return {
        "days": days,
        "next_day": next_day,
        "days_done": sum(d["done"] for d in days),
        "started": db.get_setting("plan_started"),
        "bank": {
            "total": total,
            "ready": sum(r["task_status"] == "ready" for r in rows),
            "days_ready_ahead": ready_ahead,
            "autofill": bool(config.get("bank_autofill")),
            **filler_state(),
        },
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


def prepare_item(item_id: int) -> dict:
    """For the Plan page's "Prepare now": returns {task_id} if ready, else starts a job and returns {task_id, job_id}."""
    from . import jobs

    item = db.query_one("SELECT p.*, t.status task_status FROM plan_items p LEFT JOIN tasks t ON t.id=p.task_id "
                        "WHERE p.id=?", (item_id,))
    if not item:
        raise KeyError(item_id)
    if item["task_status"] == "ready":
        return {"task_id": item["task_id"]}
    if item["task_status"] == "generating":  # already being prepared (by the filler or an earlier click)
        return {"task_id": item["task_id"], "busy": True}
    if item["task_id"] and item["task_status"] == "failed":
        _drop_failed(item_id, item["task_id"], count_failure=False)
    task_id = _assign_new_task(item_id, item["kind"])
    job_id = jobs.start(f"generate-{item['kind']}", generation.run_generation, item["kind"], task_id)
    return {"task_id": task_id, "job_id": job_id}


# ---------------- background filler ----------------

_filler = {"thread": None, "item_id": None, "current": None, "message": None,
           "paused_until": None, "pause_reason": None, "last_error": None}
_lock = threading.Lock()
_wake = threading.Event()


def filler_state() -> dict:
    paused = _filler["paused_until"]
    return {
        "running": _filler["thread"] is not None and _filler["thread"].is_alive(),
        "current": _filler["current"],
        "message": _filler["message"],
        "paused_until": paused.isoformat() if paused else None,
        "pause_reason": _filler["pause_reason"],
        "last_error": _filler["last_error"],
    }


def start_filler() -> None:
    with _lock:
        if _filler["thread"] and _filler["thread"].is_alive():
            return
        t = threading.Thread(target=_loop, name="plan-filler", daemon=True)
        _filler["thread"] = t
        t.start()


def wake() -> None:
    """Re-check now (e.g. the user just turned autofill on)."""
    _filler["paused_until"] = None
    _filler["pause_reason"] = None
    _wake.set()


def _sleep(seconds: float) -> None:
    _wake.wait(seconds)
    _wake.clear()


def _claude_ready() -> bool:
    if claude.backend() == "claude_code":
        return claude_code.status()["ready"]
    return auth.resolve()["method"] != "none"


def _next_item() -> dict | None:
    return db.query_one(
        "SELECT p.id, p.day, p.kind, p.task_id, t.status task_status FROM plan_items p "
        "LEFT JOIN tasks t ON t.id=p.task_id "
        "WHERE (p.task_id IS NULL OR t.status IS NULL OR t.status='failed') AND p.failures < ? "
        "ORDER BY p.day, p.slot LIMIT 1", (MAX_FAILURES,))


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
    def __init__(self, label: str):
        self.label = label

    def progress(self, fraction: float, message: str) -> None:
        _filler["message"] = message


def _loop() -> None:
    log.info("Plan filler started")
    while True:
        try:
            if not config.get("bank_autofill"):
                _filler["current"] = _filler["message"] = None
                _sleep(60)
                continue
            paused = _filler["paused_until"]
            if paused and datetime.now(timezone.utc) < paused:
                _sleep(min(300, (paused - datetime.now(timezone.utc)).total_seconds()))
                continue
            _filler["paused_until"] = _filler["pause_reason"] = None
            if not _claude_ready():
                _filler["pause_reason"] = "Claude isn't connected yet."
                _sleep(300)
                continue
            ensure_plan()
            item = _next_item()
            if not item:
                _filler["current"] = _filler["message"] = None
                _sleep(600)
                continue
            if item["task_id"]:  # e.g. interrupted by a restart
                _drop_failed(item["id"], item["task_id"], count_failure=False)
            label = f"Day {item['day']} · {spec_for(item['kind'])['name']}"
            _filler.update(item_id=item["id"], current=label, message="Starting…")
            task_id = _assign_new_task(item["id"], item["kind"])
            try:
                generation.run_generation(_Progress(label), item["kind"], task_id)
                _filler["last_error"] = None
            except Exception as e:  # noqa: BLE001 - keep the filler alive
                msg = str(e)
                _filler["last_error"] = f"{label}: {msg}"
                log.warning("Plan filler: %s failed: %s", label, msg)
                wait = _pause_for(msg)
                # A usage limit or connection problem isn't the task's fault, so it doesn't count as a failure.
                _drop_failed(item["id"], task_id, count_failure=not wait)
                if wait:
                    _filler["paused_until"] = datetime.now(timezone.utc) + timedelta(seconds=wait)
                    _filler["pause_reason"] = msg
                else:
                    _sleep(60)
            finally:
                _filler.update(item_id=None, current=None, message=None)
            _sleep(10)  # be gentle with the plan's usage limits
        except Exception:  # noqa: BLE001
            log.exception("Plan filler error")
            time.sleep(60)
