"""Himalayas public remote jobs API connector."""

from __future__ import annotations

import httpx

from app.services.ingestion.base import NormalizedJob, html_to_text, parse_datetime_safe

HIMALAYAS_API_URL = "https://himalayas.app/jobs/api"


def fetch_himalayas_jobs(
    *,
    limit: int = 50,
    client: httpx.Client | None = None,
) -> list[NormalizedJob]:
    """Fetch remote jobs from Himalayas public API."""
    owns_client = client is None
    http = client or httpx.Client(timeout=15.0, follow_redirects=True)
    try:
        resp = http.get(HIMALAYAS_API_URL, params={"limit": min(limit, 50), "offset": 0})
        resp.raise_for_status()
        payload = resp.json()
    finally:
        if owns_client:
            http.close()

    raw_jobs = payload.get("jobs") or []
    results: list[NormalizedJob] = []
    for item in raw_jobs[:limit]:
        title = (item.get("title") or "").strip()
        company = (item.get("companyName") or "").strip()
        url = (item.get("applicationLink") or item.get("guid") or "").strip()
        if not (title and company and url):
            continue
        desc = html_to_text(item.get("description")) or (item.get("excerpt") or "").strip()
        if not desc:
            continue
        locs = item.get("locationRestrictions") or []
        location = ", ".join(str(x) for x in locs if x) if isinstance(locs, list) and locs else "Remote"
        min_s, max_s = item.get("minSalary"), item.get("maxSalary")
        cur = (item.get("currency") or "USD").strip()
        salary = f"{cur} {int(min_s):,} - {int(max_s):,}" if min_s and max_s else None

        results.append(
            NormalizedJob(
                source="himalayas",
                external_id=(item.get("guid") or "").strip() or None,
                url=url,
                title=title,
                company=company,
                location=location[:255],
                is_remote=True,
                salary_text=salary,
                description_text=desc,
                posted_at=parse_datetime_safe(item.get("pubDate")),
                raw_payload=item,
            )
        )
    return results
