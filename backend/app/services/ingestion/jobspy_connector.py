"""Multi-platform connector via python-jobspy (LinkedIn, Indeed, Glassdoor, ZipRecruiter, Google, Bayt)."""

from __future__ import annotations

import math
from typing import Any

from jobspy import scrape_jobs

from app.services.ingestion.base import (
    NormalizedJob,
    html_to_text,
    infer_is_remote,
    parse_datetime_safe,
)

COUNTRY_ALIASES: dict[str, str] = {
    "us": "USA",
    "usa": "USA",
    "united states": "USA",
    "uk": "UK",
    "united kingdom": "UK",
    "england": "UK",
    "london": "UK",
    "germany": "Germany",
    "berlin": "Germany",
    "munich": "Germany",
    "canada": "Canada",
    "toronto": "Canada",
    "vancouver": "Canada",
    "egypt": "Egypt",
    "cairo": "Egypt",
    "alexandria": "Egypt",
    "uae": "United Arab Emirates",
    "dubai": "United Arab Emirates",
    "abu dhabi": "United Arab Emirates",
    "france": "France",
    "paris": "France",
    "netherlands": "Netherlands",
    "amsterdam": "Netherlands",
    "india": "India",
    "bangalore": "India",
    "australia": "Australia",
    "sydney": "Australia",
}


def _clean_cell(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, float) and math.isnan(val):
        return ""
    s = str(val).strip()
    return "" if s.lower() in ("nan", "none", "nat") else s


def _resolve_country(locations: list[str], explicit_country: str) -> str:
    if explicit_country and explicit_country.strip():
        return explicit_country.strip()
    for loc in locations:
        low = loc.strip().lower()
        for key, country in COUNTRY_ALIASES.items():
            if key in low:
                return country
    return "USA"


def _format_salary(row: dict[str, Any]) -> str | None:
    min_amt = row.get("min_amount")
    max_amt = row.get("max_amount")
    currency = _clean_cell(row.get("currency")) or "$"
    interval = _clean_cell(row.get("interval"))

    def _num(v: Any) -> str | None:
        if v is None or (isinstance(v, float) and math.isnan(v)):
            return None
        try:
            f = float(v)
            return f"{int(f):,}" if f.is_integer() else f"{f:,.0f}"
        except Exception:
            return None

    lo, hi = _num(min_amt), _num(max_amt)
    if lo and hi:
        base = f"{currency}{lo} - {currency}{hi}"
    elif lo or hi:
        base = f"{currency}{lo or hi}"
    else:
        return None
    return f"{base} ({interval})" if interval else base


def _dataframe_rows_to_jobs(rows: list[dict[str, Any]], fallback_site: str) -> list[NormalizedJob]:
    results: list[NormalizedJob] = []
    for row in rows:
        site = _clean_cell(row.get("site")) or fallback_site
        url = _clean_cell(row.get("job_url")) or _clean_cell(row.get("job_url_direct"))
        title = _clean_cell(row.get("title"))
        company = _clean_cell(row.get("company"))
        if not (url and title and company):
            continue

        raw_desc = _clean_cell(row.get("description"))
        desc = html_to_text(raw_desc) if "<" in raw_desc and ">" in raw_desc else raw_desc
        if not desc:
            desc = f"{title} at {company}"

        location = _clean_cell(row.get("location")) or None
        is_remote = bool(row.get("is_remote")) if row.get("is_remote") is not None else False
        is_remote = is_remote or infer_is_remote(location, title, desc)
        posted = parse_datetime_safe(_clean_cell(row.get("date_posted")))

        results.append(
            NormalizedJob(
                source=site.lower(),
                external_id=_clean_cell(row.get("id")) or None,
                url=url,
                title=title,
                company=company,
                location=location,
                is_remote=is_remote,
                salary_text=_format_salary(row),
                description_text=desc,
                posted_at=posted,
                raw_payload={
                    "site": site,
                    "job_type": _clean_cell(row.get("job_type")),
                    "company_url": _clean_cell(row.get("company_url")),
                },
            )
        )
    return results


def fetch_jobspy_site(
    *,
    site: str,
    search_terms: list[str],
    locations: list[str],
    remote_preference: str = "any",
    country_indeed: str = "USA",
    hours_old: int = 168,
    results_wanted: int = 15,
) -> list[NormalizedJob]:
    """Fetch jobs from a single major platform via python-jobspy."""
    term = (search_terms[0] if search_terms else "Software Engineer").strip()
    location_str = locations[0].strip() if locations else ("Remote" if remote_preference == "remote" else "")
    country = _resolve_country(locations, country_indeed)

    kwargs: dict[str, Any] = {
        "site_name": [site],
        "search_term": term,
        "results_wanted": results_wanted,
        "hours_old": hours_old,
        "country_indeed": country,
        "is_remote": remote_preference == "remote",
        "verbose": 0,
    }
    if location_str:
        kwargs["location"] = location_str
    if site == "linkedin":
        kwargs["linkedin_fetch_description"] = True
    if site == "google":
        loc_part = f" in {location_str}" if location_str else ""
        kwargs["google_search_term"] = f"{term} jobs{loc_part}"

    df = scrape_jobs(**kwargs)
    if df is None or getattr(df, "empty", True):
        return []
    rows = df.to_dict(orient="records")
    return _dataframe_rows_to_jobs(rows, fallback_site=site)
