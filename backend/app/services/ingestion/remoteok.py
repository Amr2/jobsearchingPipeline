"""RemoteOK public JSON API connector."""

from __future__ import annotations

import httpx

from app.services.ingestion.base import NormalizedJob, html_to_text, parse_datetime_safe

REMOTEOK_API_URL = "https://remoteok.com/api"


def fetch_remoteok_jobs(
    *,
    limit: int = 50,
    client: httpx.Client | None = None,
) -> list[NormalizedJob]:
    """Fetch remote tech postings from RemoteOK's public API."""
    owns_client = client is None
    http = client or httpx.Client(
        timeout=15.0,
        follow_redirects=True,
        headers={"User-Agent": "jobsearchingPipeline/1.0"},
    )
    try:
        resp = http.get(REMOTEOK_API_URL)
        resp.raise_for_status()
        payload = resp.json()
    finally:
        if owns_client:
            http.close()

    if not isinstance(payload, list):
        return []

    results: list[NormalizedJob] = []
    for item in payload:
        if not isinstance(item, dict):
            continue
        title = (item.get("position") or "").strip()
        company = (item.get("company") or "").strip()
        url = (item.get("url") or "").strip()
        if not (title and company and url):
            continue
        if url.startswith("/"):
            url = f"https://remoteok.com{url}"
        tags = ", ".join(str(t) for t in (item.get("tags") or []) if t)
        desc = html_to_text(item.get("description"))
        if tags:
            desc = f"{desc}\n\nTags: {tags}".strip()
        if not desc:
            continue

        s_min, s_max = item.get("salary_min"), item.get("salary_max")
        salary = f"${s_min:,} - ${s_max:,}" if s_min and s_max else None
        results.append(
            NormalizedJob(
                source="remoteok",
                external_id=str(item.get("id")) if item.get("id") is not None else None,
                url=url,
                title=title,
                company=company,
                location=(item.get("location") or "Remote").strip(),
                is_remote=True,
                salary_text=salary,
                description_text=desc,
                posted_at=parse_datetime_safe(item.get("date") or item.get("epoch")),
                raw_payload=item,
            )
        )
        if len(results) >= limit:
            break
    return results
