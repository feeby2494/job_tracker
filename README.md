# Job Scraper — AI-Powered Job Tracker

A local job scraper and tracking dashboard built with FastAPI, Streamlit, and SQLite.
Scrapes Indeed via RSS feed or Selenium, stores results in a local database,
and lets you track application status from a clean dashboard.

No account needed. No API key. Runs on your machine.

![Python](https://img.shields.io/badge/Python-3.12-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-green)
![Streamlit](https://img.shields.io/badge/Streamlit-1.33+-red)

---

## What It Does

- Scrapes Indeed job listings (RSS = fast, Selenium = full browser)
- Stores jobs in a local SQLite database — no duplicates
- Dashboard to filter, track, and update application status
- Status pipeline: `new → watching → applied → passed`
- Charts showing job breakdown by source and status
- RAG-ready database for future Claude/LLM scoring against your resume

---

## Requirements

- Python 3.12
- Google Chrome (for Selenium scraping)
- Linux or Mac (Windows should work but untested)

---

## Setup

**1. Clone the repo**
```bash
git clone <repo-url>
cd job_scraper
```

**2. Create virtual environment**
```bash
python3.12 -m venv venv
```

**3. Activate it**
```bash
# Linux / Mac
source venv/bin/activate

# Windows
venv\Scripts\activate
```

**4. Install dependencies**
```bash
pip install -r requirements.txt
```

That's it. No database setup needed — it creates itself on first run.

---

## Running

You need two terminals.

**Terminal 1 — Start the API server:**
```bash
source venv/bin/activate
uvicorn api.main:app --reload --port 8000
```

**Terminal 2 — Start the dashboard:**
```bash
source venv/bin/activate
streamlit run dashboard/app.py
```

Then open your browser to `http://localhost:8501`

To access from another device on your network:
```bash
streamlit run dashboard/app.py --server.address 0.0.0.0 --server.port 8501
```
Then go to `http://<your-machine-ip>:8501`

---

## How to Use

1. Open the dashboard at `http://localhost:8501`
2. In the **sidebar**, enter your search:
   - **Source:** `indeed_rss` (fast) or `indeed_selenium` (more detail)
   - **Query:** use full words — `"machine learning engineer"` not `"AI"` (Indeed misreads short terms)
   - **Location:** `Dallas, TX` or `Remote`
3. Hit **Scrape now**
4. Jobs appear in the main table
5. Click any job to expand it — update status with the buttons on the right
6. Use filters to narrow results by status, source, or keyword

**Good search terms:**
- `machine learning engineer`
- `python developer`
- `LLM engineer`
- `software engineer python`
- `artificial intelligence engineer`

---

## Project Structure

```
job_scraper/
├── api/                    # FastAPI server (runs in background)
│   ├── main.py             # App entry point
│   └── routes/
│       ├── scrape.py       # POST /scrape — triggers a scrape
│       └── jobs.py         # GET/PATCH/DELETE /jobs
│
├── scraper/                # Scraper logic
│   ├── models.py           # Job data schema (Pydantic + SQLite)
│   ├── storage.py          # Database read/write
│   ├── orchestrator.py     # Routes to right scraper per site
│   ├── rss_scraper.py      # RSS feed — no browser needed
│   └── selenium_scraper.py # Selenium — full browser, JS rendering
│
├── dashboard/
│   └── app.py              # Streamlit dashboard
│
├── data/
│   └── jobs.db             # SQLite database (auto-created)
│
├── requirements.txt
└── venv/                   # Virtual environment (not in git)
```

---

## Architecture

```
Streamlit dashboard
       ↕ HTTP
FastAPI server (port 8000)
       ↕
Orchestrator → RSS scraper (fast, no browser)
             → Selenium scraper (Chrome, JS rendering)
       ↕
SQLite database (data/jobs.db)
```

The FastAPI server runs in the background. The dashboard calls it via HTTP.
This means you can also call the API directly or build your own frontend.

**Interactive API docs:** `http://localhost:8000/docs`

---

## Adding More Job Sites

1. Create a new scraper in `scraper/` (copy `rss_scraper.py` as a template)
2. Add it to the `SCRAPERS` dict in `scraper/orchestrator.py`
3. It appears automatically in the dashboard dropdown

---

## Future: RAG + Claude Scoring

The SQLite database stores full job descriptions. The schema includes an
`embeddings` table ready for vector storage. Next step: embed job descriptions,
score them against your resume using Claude, auto-rank results by fit.

---

## Built by

Seolynn LLC — [seolynn.com](https://seolynn.com)
Watch the build: [@CorollaYanki](https://youtube.com/@corollayanki)
