"""The Muse public jobs API connector."""

from __future__ import annotations

import httpx

from app.services.ingestion.base import (
    NormalizedJob,
    html_to_text,
    infer_is_remote,
    parse_datetime_safe,
)

THEMUSE_API_URL = "https://www.themuse.com/api/public/jobs"


def fetch_themuse_jobs(
    *,
    limit: int = 40,
    client: httpx.Client | None = None,
) -> list[NormalizedJob]:
    """Fetch public job listings from The Muse API."""
    owns_client = client is None
    http = client or httpx.Client(timeout=15.0, follow_redirects=True)
    try:
        resp = http.get(THEMUSE_API_URL, params={"page": 1})
        resp.raise_for_status()
        payload = resp.json()
    finally:
        if owns_client:
            http.close()

    results: list[NormalizedJob] = []
    for item in (payload.get("results") or [])[:limit]:
        title = (item.get("name") or "").strip()
        company = ((item.get("company") or {}).get("name") or "").strip()
        url = ((item.get("refs") or {}).get("landing_page") or "").strip()
        if not (title and company and url):
            continue
        desc = html_to_text(item.get("contents"))
        if not desc:
            continue
        locs = [str(loc.get("name") or "").strip() for loc in (item.get("locations") or []) if loc.get("name")]
        location = ", ".join(locs) if locs else None
        results.append(
            NormalizedJob(
                source="themuse",
                external_id=str(item.get("id")) if item.get("id") is not None else None,
                url=url,
                title=title,
                company=company,
                location=location[:255] if location else None,
                is_remote=infer_is_remote(location, title, desc),
                description_text=desc,
                posted_at=parse_datetime_safe(item.get("publication_date")),
                raw_payload=item,
            )
        )
    return results
