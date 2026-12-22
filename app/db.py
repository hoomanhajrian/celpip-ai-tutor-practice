"""SQLite storage (stdlib only). One short-lived connection per operation; WAL mode for safe concurrent reads.

Each profile keeps its own database, recordings and pictures in its own folder (see app/profiles.py).
Code that runs for a profile (a request, a background job) works inside `using(folder)`; with no
profile set, DATA_DIR itself is used (tests and scripts).
"""

import json
import os
import sqlite3
import threading
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("CELPIP_DATA_DIR") or BASE_DIR / "data").resolve()
MODEL_DIR = DATA_DIR / "models"  # speech models are shared by all profiles

_folder: ContextVar[Path | None] = ContextVar("celpip_profile_folder", default=None)


def home() -> Path:
    """The current profile's folder."""
    return _folder.get() or DATA_DIR


def db_path() -> Path:
    return home() / "celpip.db"


def audio_dir() -> Path:
    return home() / "audio"


def image_dir() -> Path:
    return home() / "images"


@contextmanager
def using(folder: Path):
    """Run the block against the profile whose data is in `folder`."""
    token = _folder.set(folder)
    try:
        yield
    finally:
        _folder.reset(token)

_write_lock = threading.Lock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    section TEXT NOT NULL,
    kind TEXT NOT NULL,
    title TEXT NOT NULL,
    payload TEXT NOT NULL DEFAULT '{}',
    status TEXT NOT NULL DEFAULT 'ready',
    error TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id INTEGER REFERENCES tasks(id) ON DELETE SET NULL,
    section TEXT NOT NULL,
    kind TEXT NOT NULL,
    response TEXT,
    audio_path TEXT,
    transcript TEXT,
    facts TEXT,
    result TEXT,
    overall REAL,
    status TEXT NOT NULL DEFAULT 'pending',
    error TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS grades (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    attempt_id INTEGER REFERENCES attempts(id) ON DELETE CASCADE,
    provider TEXT NOT NULL,
    model TEXT NOT NULL,
    purpose TEXT NOT NULL,
    payload TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS mistakes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    attempt_id INTEGER REFERENCES attempts(id) ON DELETE CASCADE,
    section TEXT NOT NULL,
    category TEXT NOT NULL,
    quote TEXT NOT NULL,
    fix TEXT NOT NULL,
    why TEXT NOT NULL,
    impact TEXT,  -- how much fixing it would raise the score: high / medium / low (NULL: graded before this existed)
    resolved INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS usage (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    provider TEXT NOT NULL,
    model TEXT NOT NULL,
    purpose TEXT NOT NULL,
    input_tokens INTEGER NOT NULL DEFAULT 0,
    output_tokens INTEGER NOT NULL DEFAULT 0,
    cache_read_tokens INTEGER NOT NULL DEFAULT 0,
    cache_write_tokens INTEGER NOT NULL DEFAULT 0,
    cost_usd REAL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    status TEXT NOT NULL,
    progress REAL NOT NULL DEFAULT 0,
    message TEXT,
    result TEXT,
    error TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS calibration_samples (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    section TEXT NOT NULL,
    kind TEXT NOT NULL,
    prompt TEXT NOT NULL,
    response TEXT NOT NULL,
    official TEXT NOT NULL,
    notes TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS plan_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    day INTEGER NOT NULL,
    slot INTEGER NOT NULL,
    kind TEXT NOT NULL,
    task_id INTEGER REFERENCES tasks(id) ON DELETE SET NULL,
    failures INTEGER NOT NULL DEFAULT 0,
    UNIQUE(day, slot)
);
-- One row per full practice test in the study plan; plan_items.day is the test number n.
CREATE TABLE IF NOT EXISTS plan_tests (
    n INTEGER PRIMARY KEY,
    date TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_attempts_section ON attempts(section, created_at);
CREATE INDEX IF NOT EXISTS idx_attempts_task ON attempts(task_id);
CREATE INDEX IF NOT EXISTS idx_tasks_section ON tasks(section, created_at);
CREATE INDEX IF NOT EXISTS idx_mistakes_cat ON mistakes(category, resolved);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


_ADDED_COLUMNS = [("mistakes", "impact", "TEXT")]


def _backfill_graders(c) -> None:
    """Results graded before the app recorded which model and backend graded them only kept the model chosen in
    Settings (wrong for Gemini). The usage log has the model and backend of every call: take them from the
    grading calls made between the answer and the next one."""
    rows = c.execute(
        "SELECT id, section, created_at, result FROM attempts WHERE status='graded' AND section IN ('writing','speaking') "
        "AND result IS NOT NULL AND json_extract(result, '$.provider') IS NULL ORDER BY id").fetchall()
    for a in rows:
        nxt = c.execute("SELECT created_at FROM attempts WHERE id > ? ORDER BY id LIMIT 1", (a["id"],)).fetchone()
        used = c.execute(
            "SELECT provider, model FROM usage WHERE purpose=? AND created_at >= ? AND created_at < ? ORDER BY id",
            (f"grade-{a['section']}", a["created_at"], nxt["created_at"] if nxt else "9999")).fetchall()
        if not used:
            continue
        result = json.loads(a["result"])
        models = [u["model"] for u in used]
        result.update(model=max(set(models), key=models.count), models=sorted(set(models)), provider=used[0]["provider"])
        c.execute("UPDATE attempts SET result=? WHERE id=?", (json.dumps(result), a["id"]))


def init_db(folder: Path | None = None) -> None:
    """Create or update a profile's database, and fail work that a restart interrupted."""
    with using(folder or home()):
        for d in (home(), audio_dir(), image_dir(), MODEL_DIR):
            d.mkdir(parents=True, exist_ok=True)
        with connect(create=True) as c:
            c.executescript(SCHEMA)
            # Columns added after a database was first created.
            for table, column, decl in _ADDED_COLUMNS:
                if column not in {r["name"] for r in c.execute(f"PRAGMA table_info({table})")}:
                    c.execute(f"ALTER TABLE {table} ADD COLUMN {column} {decl}")
            _backfill_graders(c)
            # Jobs that were running when the server stopped can never finish.
            c.execute("UPDATE jobs SET status='failed', error='Server restarted' WHERE status IN ('queued','running')")
            c.execute("UPDATE tasks SET status='failed', error='Server restarted' WHERE status='generating'")
            c.execute("UPDATE attempts SET status='failed', error='Server restarted' WHERE status='pending'")


class ProfileGone(sqlite3.OperationalError):
    """The profile was deleted while something was still working for it."""


@contextmanager
def connect(create: bool = False):
    path = db_path()
    if not create and not path.exists():
        # Never let late background work recreate a deleted profile's database.
        raise ProfileGone("This profile no longer exists.")
    conn = sqlite3.connect(path, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        with _write_lock:
            yield conn
            conn.commit()
    finally:
        conn.close()


def _decode(row: sqlite3.Row | None, json_fields=("payload", "facts", "result", "official")) -> dict | None:
    if row is None:
        return None
    d = dict(row)
    for f in json_fields:
        if f in d and isinstance(d[f], str):
            try:
                d[f] = json.loads(d[f])
            except json.JSONDecodeError:
                pass
    return d


def query(sql: str, params=()) -> list[dict]:
    with connect() as c:
        return [_decode(r) for r in c.execute(sql, params).fetchall()]


def query_one(sql: str, params=()) -> dict | None:
    with connect() as c:
        return _decode(c.execute(sql, params).fetchone())


def execute(sql: str, params=()) -> int:
    with connect() as c:
        cur = c.execute(sql, params)
        return cur.lastrowid


def dumps(obj) -> str:
    return json.dumps(obj, ensure_ascii=False)


# ---------- settings ----------

def get_setting(key: str, default=None):
    row = query_one("SELECT value FROM settings WHERE key=?", (key,))
    if row is None:
        return default
    try:
        return json.loads(row["value"])
    except json.JSONDecodeError:
        return row["value"]


def set_setting(key: str, value) -> None:
    execute(
        "INSERT INTO settings(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (key, json.dumps(value)),
    )
