"""
rss_scraper.py — RSS feed scraper (fast path, no browser needed)

Indeed and some other job sites publish RSS feeds — structured XML
that lists recent job postings. This is the fastest and most reliable
scrape method because it doesn't require launching a browser.

Use this first. Fall back to Selenium only if RSS doesn't have enough detail.
"""

import re
from typing import Optional

import feedparser  # pip install feedparser

from scraper.models import Job, make_job_id, now_iso

# Indeed RSS URL template.
# Replace {query} and {location} before fetching.
# sort=date = newest first
INDEED_RSS_URL = (
    "https://rss.indeed.com/rss"
    "?q={query}&l={location}&sort=date"
)


def scrape_indeed_rss(query: str, location: str) -> list[Job]:
    """
    Fetch and parse Indeed RSS feed for the given search.

    Args:
        query:    Job search term, e.g. "AI orchestrator"
        location: Location string, e.g. "Dallas, TX"

    Returns:
        List of Job objects ready to be saved to the database.
    """
    url = INDEED_RSS_URL.format(
        query=query.replace(" ", "+"),
        # Comma needs to be %2C in URLs
        location=location.replace(" ", "+").replace(",", "%2C"),
    )

    # feedparser handles the HTTP request AND XML parsing for us
    feed = feedparser.parse(url)

    jobs = []
    for entry in feed.entries:
        raw_title    = entry.get("title", "")
        raw_summary  = entry.get("summary", "")

        job = Job(
            id=make_job_id(entry.link),
            title=_parse_title(raw_title),
            company=_parse_company(raw_title, entry),
            location=_parse_location(raw_title, location),
            salary=_extract_salary(raw_summary),
            url=entry.link,
            site="indeed_rss",
            description=_strip_html(raw_summary),
            date_posted=entry.get("published"),
            date_scraped=now_iso(),
        )
        jobs.append(job)

    return jobs


# ---------------------------------------------------------------------------
# Private helpers — parsing RSS fields into clean strings
# ---------------------------------------------------------------------------

def _strip_html(text: str) -> str:
    """Remove HTML tags from a string, leaving plain text."""
    return re.sub(r"<[^>]+>", "", text).strip()


def _parse_title(raw: str) -> str:
    """
    Indeed RSS titles look like: "Job Title - Company Name - City, ST"
    We want just the first segment.
    """
    return raw.split(" - ")[0].strip()


def _parse_company(raw: str, entry) -> str:
    """
    Try the 'author' field first. If missing, pull the second segment
    of the title string ('Title - Company - Location').
    """
    if hasattr(entry, "author") and entry.author:
        return entry.author.strip()
    parts = raw.split(" - ")
    return parts[1].strip() if len(parts) >= 2 else "Unknown"


def _parse_location(raw: str, fallback: str) -> str:
    """
    Location is usually the last segment of the title string.
    Falls back to the search location if not found.
    """
    parts = raw.split(" - ")
    return parts[-1].strip() if len(parts) >= 3 else fallback


def _extract_salary(text: str) -> Optional[str]:
    """
    Search the description for salary patterns.
    Matches things like:  $80,000 a year | $25 - $35 an hour | $90k–$120k
    """
    pattern = (
        r"\$[\d,]+(?:k)?"               # $80,000 or $80k
        r"(?:\s*[-–]\s*\$[\d,]+(?:k)?)?"  # optional range: - $120k
        r"(?:\s*(?:a year|an hour|/yr|/hr))?"  # optional period
    )
    match = re.search(pattern, text, re.IGNORECASE)
    return match.group(0).strip() if match else None
