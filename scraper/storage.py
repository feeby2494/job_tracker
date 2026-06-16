"""
storage.py — SQLite database operations

All database reads and writes live here. The rest of the app calls
these functions — no raw SQL is scattered around other files.

SQLite is a file-based database (no separate server process needed).
The database lives at data/jobs.db relative to the project root.
"""

import sqlite3
from pathlib import Path
from typing import Optional

from scraper.models import Job, CREATE_JOBS_TABLE, CREATE_EMBEDDINGS_TABLE

# Absolute path to the database file.
# Path(__file__) = this file. .parent.parent = two folders up = project root.
DB_PATH = Path(__file__).parent.parent / "data" / "jobs.db"


def get_connection() -> sqlite3.Connection:
    """
    Open and return a connection to the SQLite database.

    row_factory = sqlite3.Row makes result rows behave like dicts,
    so you can write row["title"] instead of row[0].
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """
    Create the database tables if they don't already exist.
    Safe to call on every startup — won't overwrite existing data.
    """
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with get_connection() as conn:
        conn.execute(CREATE_JOBS_TABLE)
        conn.execute(CREATE_EMBEDDINGS_TABLE)
        conn.commit()


def save_job(job: Job) -> bool:
    """
    Insert a job into the database.

    INSERT OR IGNORE skips the insert if a row with the same PRIMARY KEY
    (id) already exists — so duplicate scrapes don't create duplicate rows.

    Returns True if the job was newly inserted, False if it was a duplicate.
    """
    sql = """
        INSERT OR IGNORE INTO jobs
            (id, title, company, location, salary, url, site,
             description, date_posted, date_scraped, stage, status, tags)
        VALUES
            (:id, :title, :company, :location, :salary, :url, :site,
             :description, :date_posted, :date_scraped, :stage, :status, :tags)
    """
    with get_connection() as conn:
        # model_dump() converts the Pydantic object to a plain dict
        cursor = conn.execute(sql, job.model_dump())
        conn.commit()
        return cursor.rowcount > 0  # 1 = inserted, 0 = skipped duplicate


def get_jobs(
    status: Optional[str] = None,
    stage: Optional[str] = None,
    site: Optional[str] = None,
    keyword: Optional[str] = None,
) -> list[dict]:
    """
    Fetch jobs with optional filters. Pass no arguments to get all jobs.

    All filters are combined with AND — a job must match every filter passed.
    Keyword search checks title, company, and description.
    Results are sorted newest-scraped first.
    """
    conditions = []
    params: list = []

    if status:
        conditions.append("status = ?")
        params.append(status)
    if stage:
        conditions.append("stage = ?")
        params.append(stage)
    if site:
        conditions.append("site = ?")
        params.append(site)
    if keyword:
        # LIKE with % wildcards = "contains" search (case-insensitive in SQLite)
        conditions.append("(title LIKE ? OR company LIKE ? OR description LIKE ?)")
        like = f"%{keyword}%"
        params.extend([like, like, like])

    where_clause = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    sql = f"SELECT * FROM jobs {where_clause} ORDER BY date_scraped DESC"

    with get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
        return [dict(row) for row in rows]


def get_job_by_id(job_id: str) -> Optional[dict]:
    """Fetch a single job by its ID. Returns None if not found."""
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        return dict(row) if row else None


def update_job(job_id: str, **fields) -> None:
    """
    Update one or more columns on a job row.

    Uses **kwargs so you can pass any column by name:
        update_job("abc123", status="applied")
        update_job("abc123", status="applied", stage="scored")
    """
    if not fields:
        return
    # Build "col1 = ?, col2 = ?" from the dict keys
    assignments = ", ".join(f"{key} = ?" for key in fields)
    values = list(fields.values()) + [job_id]
    sql = f"UPDATE jobs SET {assignments} WHERE id = ?"
    with get_connection() as conn:
        conn.execute(sql, values)
        conn.commit()


def delete_job(job_id: str) -> None:
    """Permanently remove a job from the database."""
    with get_connection() as conn:
        conn.execute("DELETE FROM jobs WHERE id = ?", (job_id,))
        conn.commit()


def get_stats() -> dict:
    """Return counts grouped by status — used for the dashboard summary row."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT status, COUNT(*) as count FROM jobs GROUP BY status"
        ).fetchall()
        return {row["status"]: row["count"] for row in rows}
