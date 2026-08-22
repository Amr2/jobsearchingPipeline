"""Jobicy public remote jobs API v2 connector."""

from __future__ import annotations

import httpx

from app.services.ingestion.base import NormalizedJob, html_to_text, parse_datetime_safe

JOBICY_API_URL = "https://jobicy.com/api/v2/remote-jobs"


def fetch_jobicy_jobs(
    *,
    search_terms: list[str] | None = None,
    limit: int = 50,
    client: httpx.Client | None = None,
) -> list[NormalizedJob]:
    """Fetch remote jobs from Jobicy API v2, querying per keyword tag when provided."""
    tags: list[str] = []
    for term in search_terms or []:
        words = [w.strip().lower() for w in term.split() if len(w.strip()) >= 3]
        for w in words:
            if w not in ("senior", "junior", "lead", "staff", "engineer", "developer") and w not in tags:
                tags.append(w)
            if len(tags) >= 3:
                break
        if len(tags) >= 3:
            break

    owns_client = client is None
    http = client or httpx.Client(timeout=15.0, follow_redirects=True)
    raw_jobs: list[dict] = []
    seen_ids: set[str] = set()
    try:
        queries: list[str | None] = tags if tags else [None]
        for tag in queries:
            params: dict[str, str | int] = {"count": min(limit, 50)}
            if tag:
                params["tag"] = tag
            resp = http.get(JOBICY_API_URL, params=params)
            resp.raise_for_status()
            for item in resp.json().get("jobs") or []:
                key = str(item.get("id") or item.get("url") or "")
                if key and key not in seen_ids:
                    seen_ids.add(key)
                    raw_jobs.append(item)
    finally:
        if owns_client:
            http.close()

    results: list[NormalizedJob] = []
    for item in raw_jobs[:limit]:
        url = (item.get("url") or "").strip()
        title = (item.get("jobTitle") or "").strip()
        company = (item.get("companyName") or "").strip()
        if not (url and title and company):
            continue
        desc = html_to_text(item.get("jobDescription")) or (item.get("jobExcerpt") or "").strip()
        if not desc:
            continue
        min_s, max_s = item.get("annualSalaryMin"), item.get("annualSalaryMax")
        cur = (item.get("salaryCurrency") or "USD").strip()
        salary = f"{cur} {min_s} - {max_s}" if min_s and max_s else None

        results.append(
            NormalizedJob(
                source="jobicy",
                external_id=str(item.get("id")) if item.get("id") is not None else None,
                url=url,
                title=title,
                company=company,
                location=(item.get("jobGeo") or "Remote").strip(),
                is_remote=True,
                salary_text=salary,
                description_text=desc,
                posted_at=parse_datetime_safe(item.get("pubDate")),
                raw_payload=item,
            )
        )
    return results
