"""
dashboard/app.py — Streamlit job tracker dashboard

Start the dashboard:
    streamlit run dashboard/app.py

The dashboard talks to the FastAPI server running at API_BASE.
Make sure the API is running first (uvicorn api.main:app --port 8000).

Layout:
    Sidebar  — scrape controls + filters
    Top row  — stat counters (total, watching, applied, passed)
    Main     — job table with inline status buttons
    Bottom   — charts (status breakdown, sites)
"""

import requests
import pandas as pd
import plotly.express as px
import streamlit as st

# Base URL of the FastAPI server — change port if needed
API_BASE = "http://localhost:8000"

# Status options and the color badge shown in the table
STATUS_OPTIONS = ["new", "watching", "applied", "passed"]
STATUS_COLORS = {
    "new":      "🔵",
    "watching": "🟡",
    "applied":  "🟢",
    "passed":   "🔴",
}

# ---------------------------------------------------------------------------
# Page config — must be the first Streamlit call
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Job Scraper",
    page_icon="💼",
    layout="wide",
)


# ---------------------------------------------------------------------------
# Helper functions — all API calls live here
# ---------------------------------------------------------------------------

def api_get(path: str, params: dict = {}) -> list | dict | None:
    """GET request to the API. Returns parsed JSON or None on failure."""
    try:
        r = requests.get(f"{API_BASE}{path}", params=params, timeout=10)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        st.error(f"API error (GET {path}): {e}")
        return None


def api_post(path: str, body: dict) -> dict | None:
    """POST request to the API. Returns parsed JSON or None on failure."""
    try:
        r = requests.post(f"{API_BASE}{path}", json=body, timeout=60)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        st.error(f"API error (POST {path}): {e}")
        return None


def api_patch(path: str, body: dict) -> bool:
    """PATCH request to the API. Returns True if successful."""
    try:
        r = requests.patch(f"{API_BASE}{path}", json=body, timeout=10)
        r.raise_for_status()
        return True
    except Exception as e:
        st.error(f"API error (PATCH {path}): {e}")
        return False


def api_delete(path: str) -> bool:
    """DELETE request to the API. Returns True if successful."""
    try:
        r = requests.delete(f"{API_BASE}{path}", timeout=10)
        r.raise_for_status()
        return True
    except Exception as e:
        st.error(f"API error (DELETE {path}): {e}")
        return False


# ---------------------------------------------------------------------------
# Sidebar — scrape controls and filters
# ---------------------------------------------------------------------------

with st.sidebar:
    st.title("💼 Job Scraper")
    st.divider()

    # --- Scrape controls ---
    st.subheader("🔍 Run a Scrape")

    scrape_site = st.selectbox(
        "Source",
        options=["indeed_rss", "linkedin", "indeed_selenium", "monster"],
        help="RSS is fastest. LinkedIn uses public API. Selenium sites need Chrome.",
    )
    scrape_query = st.text_input("Search query", value="artificial intelligence engineer")
    scrape_location = st.text_input("Location", value="Dallas, TX")

    if st.button("▶ Scrape now", use_container_width=True, type="primary"):
        with st.spinner("Scraping... (Selenium may take ~30s)"):
            result = api_post("/scrape/", {
                "site": scrape_site,
                "query": scrape_query,
                "location": scrape_location,
            })
        if result:
            st.success(
                f"Done! {result['new']} new jobs, "
                f"{result['duplicates']} duplicates skipped."
            )
            st.rerun()  # Refresh the job table

    st.divider()

    # --- Filters ---
    st.subheader("🎛 Filters")

    filter_status = st.selectbox(
        "Status", options=["(all)"] + STATUS_OPTIONS
    )
    filter_site = st.selectbox(
        "Site", options=["(all)", "indeed_rss", "linkedin", "indeed_selenium", "monster"]
    )
    filter_keyword = st.text_input("Keyword search", placeholder="python, fastapi…")

    st.divider()
    st.caption("API: " + API_BASE)


# ---------------------------------------------------------------------------
# Build filter params from sidebar selections
# ---------------------------------------------------------------------------

params = {}
if filter_status != "(all)":
    params["status"] = filter_status
if filter_site != "(all)":
    params["site"] = filter_site
if filter_keyword:
    params["keyword"] = filter_keyword


# ---------------------------------------------------------------------------
# Fetch data from API
# ---------------------------------------------------------------------------

jobs_data  = api_get("/jobs/", params=params) or []
stats_data = api_get("/jobs/stats") or {}


# ---------------------------------------------------------------------------
# Top — stat counters
# ---------------------------------------------------------------------------

st.title("Job Tracker")

col1, col2, col3, col4, col5 = st.columns(5)
col1.metric("Total",    len(jobs_data))
col2.metric("🔵 New",     stats_data.get("new",      0))
col3.metric("🟡 Watching", stats_data.get("watching", 0))
col4.metric("🟢 Applied",  stats_data.get("applied",  0))
col5.metric("🔴 Passed",   stats_data.get("passed",   0))

st.divider()


# ---------------------------------------------------------------------------
# Main — job table
# ---------------------------------------------------------------------------

if not jobs_data:
    st.info("No jobs found. Run a scrape from the sidebar or adjust your filters.")
else:
    st.subheader(f"{len(jobs_data)} job{'s' if len(jobs_data) != 1 else ''} found")

    for job in jobs_data:
        badge   = STATUS_COLORS.get(job["status"], "⚪")
        salary  = job.get("salary") or "—"
        company = job.get("company") or "Unknown"

        # Each job is an expander — click to see details and actions
        with st.expander(
            f"{badge} **{job['title']}** — {company} | {job['location']} | {salary}"
        ):
            col_left, col_right = st.columns([3, 1])

            with col_left:
                st.markdown(f"**Site:** {job['site']}  |  **Stage:** {job['stage']}")
                st.markdown(f"**Posted:** {job.get('date_posted') or '—'}  |  **Scraped:** {job['date_scraped'][:10]}")
                if job.get("tags"):
                    st.markdown(f"**Tags:** {job['tags']}")
                if job.get("description"):
                    st.markdown("**Description:**")
                    # Show first 600 chars of description to keep the UI compact
                    desc = job["description"]
                    st.text(desc[:600] + ("…" if len(desc) > 600 else ""))
                st.markdown(f"[Open posting ↗]({job['url']})")

            with col_right:
                st.markdown("**Update status:**")
                for status in STATUS_OPTIONS:
                    # Highlight the current status button
                    btn_type = "primary" if status == job["status"] else "secondary"
                    if st.button(
                        f"{STATUS_COLORS[status]} {status.capitalize()}",
                        key=f"status_{job['id']}_{status}",
                        use_container_width=True,
                        type=btn_type,
                    ):
                        if api_patch(f"/jobs/{job['id']}", {"status": status}):
                            st.rerun()

                st.markdown("---")
                if st.button(
                    "🗑 Remove",
                    key=f"del_{job['id']}",
                    use_container_width=True,
                ):
                    if api_delete(f"/jobs/{job['id']}"):
                        st.rerun()


# ---------------------------------------------------------------------------
# Bottom — charts (only shown when there's data)
# ---------------------------------------------------------------------------

if jobs_data:
    st.divider()
    st.subheader("📊 Breakdown")

    chart_col1, chart_col2 = st.columns(2)

    df = pd.DataFrame(jobs_data)

    with chart_col1:
        # Pie chart — jobs by status
        status_counts = df["status"].value_counts().reset_index()
        status_counts.columns = ["status", "count"]
        fig = px.pie(
            status_counts,
            names="status",
            values="count",
            title="By Status",
            color_discrete_sequence=px.colors.qualitative.Set2,
        )
        st.plotly_chart(fig, use_container_width=True)

    with chart_col2:
        # Bar chart — jobs by site/source
        site_counts = df["site"].value_counts().reset_index()
        site_counts.columns = ["site", "count"]
        fig = px.bar(
            site_counts,
            x="site",
            y="count",
            title="By Source",
            color="site",
            color_discrete_sequence=px.colors.qualitative.Pastel,
        )
        st.plotly_chart(fig, use_container_width=True)
