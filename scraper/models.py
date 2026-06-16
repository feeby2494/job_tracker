"""
models.py — Job data schema

Defines what a "job" looks like as a Python object (Pydantic model)
and the SQL that creates the database tables.

Pydantic automatically validates types when you create a Job —
if you pass a number where a string is expected, it raises a clear error.
"""

import hashlib
from datetime import datetime
from typing import Optional

from pydantic import BaseModel


# ---------------------------------------------------------------------------
# Pydantic model — one Job object in Python
# Optional[str] means the field can be a string OR None (not provided).
# Fields with = "value" have a default and don't need to be passed in.
# ---------------------------------------------------------------------------

class Job(BaseModel):
    id: str                             # Unique ID — MD5 hash of the job URL
    title: str                          # e.g. "AI Orchestration Engineer"
    company: str                        # e.g. "Acme Corp"
    location: str                       # e.g. "Dallas, TX" or "Remote"
    salary: Optional[str] = None        # e.g. "$90k–$120k/yr" (often missing)
    url: str                            # Direct link to the posting
    site: str                           # "indeed_rss" | "indeed_selenium"
    description: Optional[str] = None  # Full job description text
    date_posted: Optional[str] = None  # Date from the job site (varies in format)
    date_scraped: str                   # ISO timestamp of when we fetched it
    # Pipeline stage — tracks how far along processing this job is
    # raw → parsed → scored → applied
    stage: str = "raw"
    # User-set status for tracking applications
    # new → watching → applied → passed
    status: str = "new"
    # Comma-separated skill keywords that matched, e.g. "python,fastapi,llm"
    tags: str = ""


# ---------------------------------------------------------------------------
# SQL schema — run once at startup to create tables if they don't exist
# "IF NOT EXISTS" means it's safe to call on every startup
# ---------------------------------------------------------------------------

CREATE_JOBS_TABLE = """
CREATE TABLE IF NOT EXISTS jobs (
    id           TEXT PRIMARY KEY,
    title        TEXT NOT NULL,
    company      TEXT NOT NULL,
    location     TEXT NOT NULL,
    salary       TEXT,
    url          TEXT NOT NULL,
    site         TEXT NOT NULL,
    description  TEXT,
    date_posted  TEXT,
    date_scraped TEXT NOT NULL,
    stage        TEXT NOT NULL DEFAULT 'raw',
    status       TEXT NOT NULL DEFAULT 'new',
    tags         TEXT NOT NULL DEFAULT ''
);
"""

# Placeholder table for future RAG embeddings (vector search against your resume)
CREATE_EMBEDDINGS_TABLE = """
CREATE TABLE IF NOT EXISTS embeddings (
    job_id TEXT PRIMARY KEY,
    vector BLOB,
    FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE CASCADE
);
"""


def make_job_id(url: str) -> str:
    """Generate a stable unique ID from a URL using MD5 hashing.
    Same URL always produces the same ID — used to detect duplicates."""
    return hashlib.md5(url.encode()).hexdigest()


def now_iso() -> str:
    """Return the current UTC time as an ISO 8601 string, e.g. '2026-06-11T14:30:00'."""
    return datetime.utcnow().isoformat()
