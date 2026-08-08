"""Remotive public remote jobs API connector (strict per-role querying, no unfiltered fallback)."""

from __future__ import annotations

import httpx

from app.services.ingestion.base import NormalizedJob, html_to_text, parse_datetime_safe

REMOTIVE_API_URL = "https://remotive.com/api/remote-jobs"


def fetch_remotive_jobs(
    *,
    search_terms: list[str] | None = None,
    limit: int = 50,
    client: httpx.Client | None = None,
) -> list[NormalizedJob]:
    """Fetch remote job listings from Remotive's public JSON API.

    When search_terms are supplied, queries each role individually (up to 4 queries)
    and never falls back to random unfiltered listings.
    """
    terms = [t.strip() for t in (search_terms or []) if t.strip()][:4]
    queries: list[str | None] = list(terms) if terms else [None]

    owns_client = client is None
    http = client or httpx.Client(timeout=15.0, follow_redirects=True)
    raw_jobs: list[dict] = []
    seen_keys: set[str] = set()
    try:
        for q in queries:
            params: dict[str, str | int] = {"limit": limit}
            if q:
                params["search"] = q
            resp = http.get(REMOTIVE_API_URL, params=params)
            resp.raise_for_status()
            for item in resp.json().get("jobs") or []:
                key = str(item.get("id") or item.get("url") or "")
                if key and key not in seen_keys:
                    seen_keys.add(key)
                    raw_jobs.append(item)
    finally:
        if owns_client:
            http.close()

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
        results.append(
            NormalizedJob(
                source="remotive",
                external_id=str(item.get("id")) if item.get("id") is not None else None,
                url=url,
                title=title,
                company=company,
                location=(item.get("candidate_required_location") or "Remote").strip(),
                is_remote=True,
                salary_text=(item.get("salary") or "").strip() or None,
                description_text=desc,
                posted_at=parse_datetime_safe(item.get("publication_date")),
                raw_payload=item,
            )
        )
    return results
