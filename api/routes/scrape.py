"""
api/routes/scrape.py — POST /scrape

Triggers a scrape job. Streamlit (or any HTTP client) sends a POST
request with the site, search query, and location. This route runs
the appropriate scraper and returns a summary.

Note: Selenium scrapes take 10–30 seconds. RSS scrapes are near-instant.
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from scraper.orchestrator import run_scrape

router = APIRouter()


class ScrapeRequest(BaseModel):
    """Shape of the JSON body sent to POST /scrape."""
    site: str       # "indeed_rss" or "indeed_selenium"
    query: str      # e.g. "AI orchestrator engineer"
    location: str   # e.g. "Dallas, TX" or "Remote"


@router.post("/")
def trigger_scrape(request: ScrapeRequest):
    """
    Run a scrape job and return a summary of results.

    Example request body:
        { "site": "indeed_rss", "query": "python developer", "location": "Dallas, TX" }

    Example response:
        { "site": "indeed_rss", "new": 12, "duplicates": 3, "total_found": 15 }
    """
    try:
        result = run_scrape(
            site=request.site,
            query=request.query,
            location=request.location,
        )
        return result
    except ValueError as e:
        # Unknown site key — return a 400 Bad Request with the error message
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        # Scraper crashed (network error, site changed layout, etc.)
        raise HTTPException(status_code=500, detail=f"Scrape failed: {str(e)}")
