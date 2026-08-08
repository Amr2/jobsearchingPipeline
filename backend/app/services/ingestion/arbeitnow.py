"""Arbeitnow public job board API connector."""

from __future__ import annotations

import httpx

from app.services.ingestion.base import (
    NormalizedJob,
    html_to_text,
    infer_is_remote,
    parse_datetime_safe,
)

ARBEITNOW_API_URL = "https://www.arbeitnow.com/api/job-board-api"


def fetch_arbeitnow_jobs(
    *,
    limit: int = 50,
    client: httpx.Client | None = None,
) -> list[NormalizedJob]:
    """Fetch public job postings from Arbeitnow's unauthenticated JSON API."""
    owns_client = client is None
    http = client or httpx.Client(timeout=15.0, follow_redirects=True)
    try:
        resp = http.get(ARBEITNOW_API_URL)
        resp.raise_for_status()
        payload = resp.json()
    finally:
        if owns_client:
            http.close()

    raw_jobs = payload.get("data") or []
    results: list[NormalizedJob] = []
    for item in raw_jobs[:limit]:
        url = (item.get("url") or "").strip()
        title = (item.get("title") or "").strip()
        company = (item.get("company_name") or "").strip()
        if not (url and title and company):
            continue
        desc = html_to_text(item.get("description"))
        if not desc:
            continue
        location = (item.get("location") or "").strip() or None
        is_remote = bool(item.get("remote")) or infer_is_remote(location, title, desc)
        results.append(
            NormalizedJob(
                source="arbeitnow",
                external_id=(item.get("slug") or "").strip() or None,
                url=url,
                title=title,
                company=company,
                location=location,
                is_remote=is_remote,
                salary_text=None,
                description_text=desc,
                posted_at=parse_datetime_safe(item.get("created_at")),
                raw_payload=item,
            )
        )
    return results
