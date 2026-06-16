"""
orchestrator.py — Scraper router

Decides which scraper to use based on the requested site/method,
runs it, and saves results to the database.

To add a new site: import its scraper function and add it to SCRAPERS.
"""

from scraper.models import Job
from scraper.rss_scraper import scrape_indeed_rss
from scraper.selenium_scraper import scrape_indeed_selenium, enrich_job_description
from scraper.linkedin_scraper import scrape_linkedin
from scraper.monster_scraper import scrape_monster
from scraper.storage import save_job, update_job


# Registry of available scrapers.
# Key = site identifier the API receives.
# Value = the scraper function to call (must accept query and location args).
SCRAPERS: dict = {
    "indeed_rss":      scrape_indeed_rss,      # Fast — no browser, RSS only
    "indeed_selenium": scrape_indeed_selenium,  # Slower — full browser, more detail
    "linkedin":        scrape_linkedin,         # LinkedIn public guest API, no login
    "monster":         scrape_monster,          # Monster.com via headless Chrome
}


def run_scrape(site: str, query: str, location: str) -> dict:
    """
    Run a scrape for the given site and persist results to SQLite.

    Args:
        site:     Key from SCRAPERS, e.g. "indeed_rss"
        query:    Search term, e.g. "AI orchestrator engineer"
        location: Location, e.g. "Dallas, TX" or "Remote"

    Returns:
        Summary dict with counts of new vs duplicate jobs.

    Raises:
        ValueError: If the site key is not in SCRAPERS.
    """
    scraper_fn = SCRAPERS.get(site)
    if not scraper_fn:
        raise ValueError(
            f"Unknown site '{site}'. "
            f"Available options: {list(SCRAPERS.keys())}"
        )

    # Run the scraper — returns a list of Job objects
    jobs: list[Job] = scraper_fn(query=query, location=location)

    new_count = 0
    dupe_count = 0

    for job in jobs:
        inserted = save_job(job)
        if inserted:
            new_count += 1
        else:
            dupe_count += 1

    return {
        "site": site,
        "query": query,
        "location": location,
        "total_found": len(jobs),
        "new": new_count,
        "duplicates": dupe_count,
    }


def enrich_job(job_id: str, url: str) -> bool:
    """
    Fetch the full job description for a single posting and save it.
    Uses Selenium to load the individual job page.

    Returns True if description was successfully fetched, False otherwise.
    """
    description = enrich_job_description(url)
    if description:
        update_job(job_id, description=description, stage="parsed")
        return True
    return False
