"""
api/main.py — FastAPI application entry point

Start the API server in one terminal:
    cd jobs/job_scraper
    uvicorn api.main:app --reload --port 8000

Then open http://localhost:8000/docs in a browser for the interactive
API explorer — you can test every endpoint without writing any code.

Start the Streamlit dashboard in a second terminal:
    streamlit run dashboard/app.py
"""

from fastapi import FastAPI

from api.routes import jobs, scrape
from scraper.storage import init_db

# Create the FastAPI application
app = FastAPI(
    title="Job Scraper API",
    description=(
        "Scrapes job listings from Indeed (RSS + Selenium) "
        "and stores them in a local SQLite database. "
        "RAG-ready: descriptions are stored for future LLM scoring."
    ),
    version="0.1.0",
)


@app.on_event("startup")
def on_startup():
    """Runs automatically when the server starts. Creates DB tables if needed."""
    init_db()


# Register route groups — each file in api/routes/ handles a slice of the API
app.include_router(scrape.router, prefix="/scrape", tags=["Scraping"])
app.include_router(jobs.router,   prefix="/jobs",   tags=["Jobs"])


@app.get("/", tags=["Health"])
def root():
    """Quick health check — confirms the server is up."""
    return {"status": "ok", "message": "Job Scraper API is running"}
