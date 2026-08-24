import sqlite3
from pathlib import Path

DB_PATH = "tracker.db"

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


def _connect():
    conn = sqlite3.connect(Path(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = _connect()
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
    conn.close()


def _ensure_column(conn, name, sql_type):
    columns = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(sections)").fetchall()
    }
    if name not in columns:
        conn.execute(f"ALTER TABLE sections ADD COLUMN {name} {sql_type}")


def get_section(crn):
    conn = _connect()
    row = conn.execute(
        f"SELECT {', '.join(SECTION_COLUMNS)} FROM sections WHERE crn=?",
        (str(crn),),
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def upsert_section(data):
    conn = _connect()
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
    conn.close()
