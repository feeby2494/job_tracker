"""
selenium_scraper.py — Selenium browser scraper (JS-heavy sites)

Some job sites render their listings with JavaScript — if you download
the page HTML directly, it's mostly empty. Selenium controls a real
Chrome browser (hidden, "headless") and waits for JS to run first.

Key technique: driver.execute_script() runs JavaScript *inside the
live browser page* and returns the result to Python. This lets us
query the fully-rendered DOM without parsing HTML.
"""

import time
from typing import Optional

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from webdriver_manager.chrome import ChromeDriverManager  # auto-downloads ChromeDriver

from scraper.models import Job, make_job_id, now_iso


def _make_driver() -> webdriver.Chrome:
    """
    Create and return a headless Chrome browser instance.

    webdriver_manager downloads the correct ChromeDriver version for your
    installed Chrome automatically — no manual driver management needed.
    """
    options = Options()
    options.add_argument("--headless")              # Run without a visible window
    options.add_argument("--no-sandbox")            # Required on some Linux systems
    options.add_argument("--disable-dev-shm-usage") # Prevents crashes in low-memory envs
    options.add_argument("--window-size=1920,1080")
    # Pretend to be a regular user browser to reduce bot detection
    options.add_argument(
        "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
    service = Service(ChromeDriverManager().install())
    return webdriver.Chrome(service=service, options=options)


def scrape_indeed_selenium(query: str, location: str, max_pages: int = 2) -> list[Job]:
    """
    Scrape Indeed search results using a real browser.
    Handles JavaScript-rendered content that RSS feeds miss.

    Args:
        query:     Search term, e.g. "AI orchestrator engineer"
        location:  Location, e.g. "Dallas, TX"
        max_pages: Pages to scrape. Each page has ~15 jobs. Default = 2 = ~30 jobs.

    Returns:
        List of Job objects.
    """
    driver = _make_driver()
    jobs = []

    try:
        for page in range(max_pages):
            offset = page * 10  # Indeed paginates with &start=0, &start=10, etc.
            url = (
                f"https://www.indeed.com/jobs"
                f"?q={query.replace(' ', '+')}"
                f"&l={location.replace(' ', '+')}"
                f"&start={offset}"
                f"&sort=date"
            )
            driver.get(url)

            # Wait up to 10 seconds for job cards to appear in the DOM
            try:
                WebDriverWait(driver, 10).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, "[data-jk]"))
                )
            except Exception:
                break  # No cards found — stop paginating

            # execute_script runs this JS block inside the live browser.
            # It queries the rendered DOM and returns a list of dicts to Python.
            job_data = driver.execute_script("""
                const cards = document.querySelectorAll('[data-jk]');
                return Array.from(cards).map(card => {
                    // Try multiple CSS selectors — Indeed changes them often
                    const titleEl  = card.querySelector('[data-testid="jobTitle"] span')
                                  || card.querySelector('.jobTitle span');
                    const compEl   = card.querySelector('[data-testid="company-name"]')
                                  || card.querySelector('.companyName');
                    const locEl    = card.querySelector('[data-testid="text-location"]')
                                  || card.querySelector('.companyLocation');
                    const salEl    = card.querySelector('[data-testid="attribute_snippet_testid"]');
                    const dateEl   = card.querySelector('[data-testid="myJobsStateDate"]')
                                  || card.querySelector('.date');

                    return {
                        jk:       card.getAttribute('data-jk'),
                        title:    titleEl ? titleEl.innerText.trim() : '',
                        company:  compEl  ? compEl.innerText.trim()  : '',
                        location: locEl   ? locEl.innerText.trim()   : '',
                        salary:   salEl   ? salEl.innerText.trim()   : null,
                        date:     dateEl  ? dateEl.innerText.trim()  : null,
                    };
                });
            """)

            for item in (job_data or []):
                # Skip cards that didn't parse correctly
                if not item.get("title") or not item.get("jk"):
                    continue

                full_url = f"https://www.indeed.com/viewjob?jk={item['jk']}"
                job = Job(
                    id=make_job_id(full_url),
                    title=item["title"],
                    company=item.get("company") or "Unknown",
                    location=item.get("location") or location,
                    salary=item.get("salary"),
                    url=full_url,
                    site="indeed_selenium",
                    description=None,       # Use enrich_job() to fetch full description
                    date_posted=item.get("date"),
                    date_scraped=now_iso(),
                )
                jobs.append(job)

            # Polite delay between pages — avoids rate limiting
            time.sleep(2)

    finally:
        # Always close the browser, even if an exception was raised above
        driver.quit()

    return jobs


def enrich_job_description(url: str) -> Optional[str]:
    """
    Open a single job posting URL and extract the full description text.

    Call this after the initial scrape to fill in the description field
    for jobs you want to score or feed to a RAG pipeline.
    """
    driver = _make_driver()
    try:
        driver.get(url)
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.ID, "jobDescriptionText"))
        )
        # Run JS to pull the text content of the description container
        return driver.execute_script("""
            const el = document.getElementById('jobDescriptionText');
            return el ? el.innerText.trim() : null;
        """)
    except Exception:
        return None
    finally:
        driver.quit()
