"""
linkedin_scraper.py — LinkedIn public job search scraper

Uses LinkedIn's public guest API endpoint — no login required.
Simpler than Selenium: just HTTP + HTML parsing with BeautifulSoup.

How it works:
    LinkedIn loads job cards via an internal API endpoint at:
        /jobs-guest/jobs/api/seeMoreJobPostings/search
    This endpoint returns raw HTML job cards, not JSON.
    We parse the HTML with BeautifulSoup to extract each field.

Limitation:
    Returns ~25 jobs per request. Full descriptions require a second
    request to the individual posting URL (see enrich step).
"""

import re
from typing import Optional

import requests
from bs4 import BeautifulSoup

from scraper.models import Job, make_job_id, now_iso

# LinkedIn's public guest job search API — no auth needed
LINKEDIN_URL = (
    "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
    "?keywords={query}&location={location}&start=0"
)

# Realistic browser headers — LinkedIn returns empty results for obvious bots
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}


def scrape_linkedin(query: str, location: str) -> list[Job]:
    """
    Fetch LinkedIn job listings using the public guest API endpoint.

    Args:
        query:    Job search term, e.g. "machine learning engineer"
        location: Location string, e.g. "Dallas, TX"

    Returns:
        List of Job objects ready to be saved to the database.
    """
    url = LINKEDIN_URL.format(
        query=query.replace(" ", "%20"),
        location=location.replace(" ", "%20").replace(",", "%2C"),
    )

    try:
        response = requests.get(url, headers=HEADERS, timeout=15)
        response.raise_for_status()
    except Exception as e:
        print(f"[linkedin] Request failed: {e}")
        return []

    # Response is raw HTML containing <li> job cards
    soup = BeautifulSoup(response.text, "html.parser")
    cards = soup.find_all("div", class_="base-card")

    jobs = []
    for card in cards:
        job = _parse_card(card, location)
        if job:
            jobs.append(job)

    print(f"[linkedin] Found {len(jobs)} jobs for '{query}' in '{location}'")
    return jobs


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------

def _parse_card(card, fallback_location: str) -> Optional[Job]:
    """Parse a single LinkedIn job card <div> into a Job object."""

    # Job title
    title_el = card.find("h3", class_="base-search-card__title")
    title = title_el.get_text(strip=True) if title_el else None
    if not title:
        return None

    # Posting URL — strip tracking params after the "?"
    link_el = card.find("a", class_="base-card__full-link")
    if not link_el:
        return None
    url = link_el.get("href", "").split("?")[0]
    if not url:
        return None

    # Company name
    company_el = card.find("h4", class_="base-search-card__subtitle")
    company = company_el.get_text(strip=True) if company_el else None

    # Location
    loc_el = card.find("span", class_="job-search-card__location")
    location = loc_el.get_text(strip=True) if loc_el else fallback_location

    # Date posted — stored as ISO date in the datetime attribute
    time_el = card.find("time")
    date_posted = time_el.get("datetime") if time_el else None

    return Job(
        id=make_job_id(url),
        title=title,
        company=company,
        location=location,
        salary=None,        # LinkedIn card view does not show salary
        url=url,
        site="linkedin",
        description=None,   # Use enrich step to fetch full description
        date_posted=date_posted,
        date_scraped=now_iso(),
    )
