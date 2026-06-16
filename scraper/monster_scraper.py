"""
monster_scraper.py — Monster.com Selenium scraper

Monster renders its job listings with JavaScript, so we use headless Chrome
(same approach as selenium_scraper.py for Indeed). We run JavaScript directly
inside the live page to pull job data from the rendered DOM.

Monster changes its CSS class names frequently. This scraper tries multiple
selector strategies and falls back gracefully if one stops working.

URL pattern:
    https://www.monster.com/jobs/search?q={query}&where={location}
"""

import time

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from webdriver_manager.chrome import ChromeDriverManager

from scraper.models import Job, make_job_id, now_iso

MONSTER_URL = "https://www.monster.com/jobs/search?q={query}&where={location}"


def _make_driver() -> webdriver.Chrome:
    """Create and return a headless Chrome WebDriver instance."""
    opts = Options()
    opts.add_argument("--headless")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--window-size=1920,1080")
    # Realistic user-agent reduces bot detection triggers
    opts.add_argument(
        "user-agent=Mozilla/5.0 (X11; Linux x86_64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
    service = Service(ChromeDriverManager().install())
    return webdriver.Chrome(service=service, options=opts)


def scrape_monster(query: str, location: str) -> list[Job]:
    """
    Scrape Monster.com job listings using headless Chrome.

    Args:
        query:    Job search term, e.g. "machine learning engineer"
        location: Location string, e.g. "Dallas, TX"

    Returns:
        List of Job objects ready to be saved to the database.
    """
    url = MONSTER_URL.format(
        query=query.replace(" ", "+"),
        location=location.replace(" ", "+").replace(",", "%2C"),
    )

    driver = _make_driver()
    raw_jobs = []

    try:
        driver.get(url)

        # Wait for job cards to appear — Monster loads them async
        try:
            WebDriverWait(driver, 12).until(
                EC.presence_of_element_located(
                    (By.CSS_SELECTOR, "[data-testid='jobTitle'], [class*='JobCard'], article[data-jobid]")
                )
            )
        except Exception:
            # Page may have loaded without matching those selectors
            time.sleep(4)

        # Run JS inside the live browser to extract job data.
        # Tries multiple selector strategies — Monster's DOM changes often.
        raw_jobs = driver.execute_script("""
            const results = [];

            // Strategy 1: data-testid attributes (current Monster structure)
            document.querySelectorAll('[data-testid="JobCard"]').forEach(card => {
                try {
                    const titleEl   = card.querySelector('[data-testid="jobTitle"]');
                    const companyEl = card.querySelector('[data-testid="company"]');
                    const locEl     = card.querySelector('[data-testid="location"]');
                    const linkEl    = card.querySelector('a[href*="monster.com"]') || card.querySelector('a');
                    if (titleEl && linkEl) {
                        results.push({
                            title:    titleEl.innerText.trim(),
                            company:  companyEl ? companyEl.innerText.trim() : null,
                            location: locEl     ? locEl.innerText.trim()     : null,
                            url:      linkEl.href,
                        });
                    }
                } catch(e) {}
            });

            if (results.length > 0) return results;

            // Strategy 2: article tags with data-jobid (older Monster structure)
            document.querySelectorAll('article[data-jobid]').forEach(card => {
                try {
                    const titleEl   = card.querySelector('h2 a, h3 a, [class*="title"] a');
                    const companyEl = card.querySelector('[class*="company"], [class*="Company"]');
                    const locEl     = card.querySelector('[class*="location"], [class*="Location"]');
                    if (titleEl) {
                        results.push({
                            title:    titleEl.innerText.trim(),
                            company:  companyEl ? companyEl.innerText.trim() : null,
                            location: locEl     ? locEl.innerText.trim()     : null,
                            url:      titleEl.href || titleEl.closest('a')?.href,
                        });
                    }
                } catch(e) {}
            });

            if (results.length > 0) return results;

            // Strategy 3: fallback — any link pointing to a Monster job opening
            document.querySelectorAll('a[href*="/job-openings/"]').forEach(link => {
                try {
                    const card  = link.closest('article') || link.closest('[class*="card"]') || link.parentElement;
                    const title = link.innerText.trim();
                    if (title && title.length > 3) {
                        results.push({
                            title:    title,
                            company:  card?.querySelector('[class*="company"]')?.innerText.trim() || null,
                            location: card?.querySelector('[class*="location"]')?.innerText.trim() || null,
                            url:      link.href,
                        });
                    }
                } catch(e) {}
            });

            return results;
        """)

    except Exception as e:
        print(f"[monster] Scrape failed: {e}")
    finally:
        driver.quit()

    # Filter out any entries with missing required fields, then build Job objects
    jobs = []
    for item in (raw_jobs or []):
        if not item.get("title") or not item.get("url"):
            continue
        jobs.append(Job(
            id=make_job_id(item["url"]),
            title=item["title"],
            company=item.get("company"),
            location=item.get("location") or location,
            salary=None,
            url=item["url"],
            site="monster",
            description=None,
            date_posted=None,
            date_scraped=now_iso(),
        ))

    print(f"[monster] Found {len(jobs)} jobs for '{query}' in '{location}'")
    return jobs
