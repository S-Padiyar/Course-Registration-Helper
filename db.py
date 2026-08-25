from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

DB_PATH = Path("tracker.db")

SECTION_COLUMNS = [
    "crn",
    "course_name",
    "instructor",
    "term",
    "seats_capacity",
    "seats_actual",
    "seats_remaining",
    "wait_capacity",
    "wait_actual",
    "wait_remaining",
    "status",
    "last_checked",
]


@contextmanager
def _connect() -> Iterator[sqlite3.Connection]:
    """Open a SQLite connection that returns rows as dictionary-like objects."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def init_db() -> None:
    """Create or migrate the local course snapshot table."""
    with _connect() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS sections (
                crn TEXT PRIMARY KEY,
                course_name TEXT,
                instructor TEXT,
                term TEXT,
                seats_capacity INTEGER,
                seats_actual INTEGER,
                seats_remaining INTEGER,
                wait_capacity INTEGER,
                wait_actual INTEGER,
                wait_remaining INTEGER,
                status TEXT,
                last_checked TEXT
            )
        """)
        _ensure_column(conn, "instructor", "TEXT")
        conn.commit()


def _ensure_column(conn: sqlite3.Connection, name: str, sql_type: str) -> None:
    columns = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(sections)").fetchall()
    }
    if name not in columns:
        conn.execute(f"ALTER TABLE sections ADD COLUMN {name} {sql_type}")


def get_section(crn: str) -> dict[str, Any] | None:
    """Return the most recent stored snapshot for a CRN."""
    with _connect() as conn:
        row = conn.execute(
            f"SELECT {', '.join(SECTION_COLUMNS)} FROM sections WHERE crn=?",
            (str(crn),),
        ).fetchone()
    return dict(row) if row else None


def upsert_section(data: dict[str, Any]) -> None:
    """Insert a new section snapshot or replace the existing one for that CRN."""
    with _connect() as conn:
        conn.execute("""
            INSERT INTO sections (crn, course_name, instructor, term, seats_capacity, seats_actual,
                seats_remaining, wait_capacity, wait_actual, wait_remaining, status, last_checked)
            VALUES (:crn, :course_name, :instructor, :term, :seats_capacity, :seats_actual,
                :seats_remaining, :wait_capacity, :wait_actual, :wait_remaining, :status, :last_checked)
            ON CONFLICT(crn) DO UPDATE SET
                seats_capacity=excluded.seats_capacity,
                seats_actual=excluded.seats_actual,
                seats_remaining=excluded.seats_remaining,
                wait_capacity=excluded.wait_capacity,
                wait_actual=excluded.wait_actual,
                wait_remaining=excluded.wait_remaining,
                status=excluded.status,
                last_checked=excluded.last_checked,
                course_name=excluded.course_name,
                instructor=excluded.instructor,
                term=excluded.term
        """, data)
        conn.commit()
