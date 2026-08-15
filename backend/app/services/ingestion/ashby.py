"""Ashby public job board posting API connector."""

from __future__ import annotations

import httpx

from app.services.ingestion.base import (
    NormalizedJob,
    html_to_text,
    infer_is_remote,
    parse_datetime_safe,
)

ASHBY_BOARD_URL = "https://api.ashbyhq.com/posting-api/job-board/{board}"


def fetch_ashby_jobs(
    board_name: str,
    *,
    limit: int = 50,
    client: httpx.Client | None = None,
) -> list[NormalizedJob]:
    """Fetch public job listings for an Ashby organization board."""
    board = board_name.strip().strip("/")
    if not board:
        return []
    owns_client = client is None
    http = client or httpx.Client(timeout=15.0, follow_redirects=True)
    try:
        resp = http.get(ASHBY_BOARD_URL.format(board=board))
        resp.raise_for_status()
        payload = resp.json()
    finally:
        if owns_client:
            http.close()

    company_name = (
        (payload.get("organizationName") or "").strip()
        or board.replace("-", " ").replace("_", " ").strip().title()
    )
    results: list[NormalizedJob] = []
    for item in (payload.get("jobs") or [])[:limit]:
        url = (item.get("jobUrl") or item.get("applyUrl") or "").strip()
        title = (item.get("title") or "").strip()
        if not (url and title):
            continue
        loc = (item.get("location") or "").strip() or None
        desc = (item.get("descriptionPlain") or "").strip() or html_to_text(item.get("descriptionHtml")) or title
        comp = (item.get("compensation", {}) or {}).get("compensationTierSummary")
        is_remote = bool(item.get("isRemote")) or infer_is_remote(loc, title, desc)
        results.append(
            NormalizedJob(
                source="ashby",
                external_id=str(item.get("id")) if item.get("id") else None,
                url=url,
                title=title,
                company=company_name,
                location=loc,
                is_remote=is_remote,
                salary_text=str(comp).strip() if comp else None,
                description_text=desc,
                posted_at=parse_datetime_safe(item.get("publishedAt")),
                raw_payload=item,
            )
        )
    return results
