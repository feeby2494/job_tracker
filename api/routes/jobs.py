"""
api/routes/jobs.py — /jobs CRUD endpoints

GET    /jobs          → list jobs (with optional filters)
GET    /jobs/{id}     → single job
PATCH  /jobs/{id}     → update status, stage, or tags
DELETE /jobs/{id}     → remove a job
"""

from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from scraper.storage import delete_job, get_job_by_id, get_jobs, get_stats, update_job

router = APIRouter()


# ---------------------------------------------------------------------------
# GET /jobs — list with optional filters
# ---------------------------------------------------------------------------

@router.get("/")
def list_jobs(
    status:  Optional[str] = Query(None, description="new | watching | applied | passed"),
    stage:   Optional[str] = Query(None, description="raw | parsed | scored | applied"),
    site:    Optional[str] = Query(None, description="indeed_rss | indeed_selenium"),
    keyword: Optional[str] = Query(None, description="Search in title, company, description"),
):
    """
    Return all stored jobs. Apply filters by passing query parameters.

    Examples:
        GET /jobs                          → all jobs
        GET /jobs?status=watching          → only jobs you're watching
        GET /jobs?keyword=python&site=indeed_rss
    """
    return get_jobs(status=status, stage=stage, site=site, keyword=keyword)


# ---------------------------------------------------------------------------
# GET /jobs/stats — dashboard summary counts
# ---------------------------------------------------------------------------

@router.get("/stats")
def job_stats():
    """Return job counts grouped by status. Used for the dashboard summary row."""
    return get_stats()


# ---------------------------------------------------------------------------
# GET /jobs/{job_id} — single job
# ---------------------------------------------------------------------------

@router.get("/{job_id}")
def get_job(job_id: str):
    """Fetch a single job by its ID."""
    job = get_job_by_id(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


# ---------------------------------------------------------------------------
# PATCH /jobs/{job_id} — update fields
# ---------------------------------------------------------------------------

class JobUpdate(BaseModel):
    """
    Fields that can be changed after a job is scraped.
    All fields are optional — only send what you want to change.
    """
    status: Optional[str] = None   # new | watching | applied | passed
    stage:  Optional[str] = None   # raw | parsed | scored | applied
    tags:   Optional[str] = None   # comma-separated matched keywords


@router.patch("/{job_id}")
def patch_job(job_id: str, update: JobUpdate):
    """
    Update one or more fields on a job.

    Example body to mark a job as applied:
        { "status": "applied", "stage": "scored" }
    """
    if not get_job_by_id(job_id):
        raise HTTPException(status_code=404, detail="Job not found")

    # Only pass fields that were actually provided (not None)
    fields = {k: v for k, v in update.model_dump().items() if v is not None}
    if fields:
        update_job(job_id, **fields)

    return {"ok": True, "updated": fields}


# ---------------------------------------------------------------------------
# DELETE /jobs/{job_id} — remove a job
# ---------------------------------------------------------------------------

@router.delete("/{job_id}")
def remove_job(job_id: str):
    """Permanently delete a job from the database."""
    if not get_job_by_id(job_id):
        raise HTTPException(status_code=404, detail="Job not found")
    delete_job(job_id)
    return {"ok": True}
