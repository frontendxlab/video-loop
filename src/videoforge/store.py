"""SQLite-backed job store for VideoForge."""

import json
import os
import sqlite3
from datetime import datetime, timezone

_db_path: str = os.environ.get(
    "VIDEOFORGE_DB_PATH",
    os.path.join(os.getcwd(), "videoforge.db"),
)

_connection: sqlite3.Connection | None = None


def _get_connection() -> sqlite3.Connection:
    global _connection
    if _connection is None:
        _connection = sqlite3.connect(_db_path, check_same_thread=False)
        _connection.execute("PRAGMA journal_mode=DELETE")
    return _connection


def init_db() -> None:
    db_path = _db_path
    # Clean stale WAL files from previous crashes
    for suffix in ("-wal", "-shm"):
        p = db_path + suffix
        if os.path.exists(p):
            os.remove(p)
    conn = _get_connection()
    conn.execute("PRAGMA journal_mode=DELETE")
    conn.execute(
        """CREATE TABLE IF NOT EXISTS jobs (
            id TEXT PRIMARY KEY,
            data TEXT,
            updated_at TEXT
        )"""
    )
    conn.commit()


def store_job(job_id: str, data: dict) -> None:
    conn = _get_connection()
    conn.execute(
        "INSERT OR REPLACE INTO jobs (id, data, updated_at) VALUES (?, ?, ?)",
        (job_id, json.dumps(data), _now()),
    )
    conn.commit()


def patch_job(job_id: str, updates: dict) -> dict | None:
    """Merge *updates* into existing job data. Returns merged dict or None."""
    existing = get_job(job_id)
    if existing is None:
        return None
    merged = {**existing, **updates}
    store_job(job_id, merged)
    return merged


def get_job(job_id: str) -> dict | None:
    conn = _get_connection()
    row = conn.execute(
        "SELECT data FROM jobs WHERE id = ?", (job_id,)
    ).fetchone()
    if row is None:
        return None
    return json.loads(row[0])


def list_jobs() -> list[dict]:
    conn = _get_connection()
    rows = conn.execute("SELECT data FROM jobs ORDER BY updated_at DESC").fetchall()
    return [json.loads(row[0]) for row in rows]


def delete_job(job_id: str) -> None:
    conn = _get_connection()
    conn.execute("DELETE FROM jobs WHERE id = ?", (job_id,))
    conn.commit()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


# Initialize at import time
init_db()
