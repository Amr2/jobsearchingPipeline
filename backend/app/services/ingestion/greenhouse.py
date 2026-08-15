"""Greenhouse public job board API connector."""

from __future__ import annotations

import httpx

from app.services.ingestion.base import (
    NormalizedJob,
    html_to_text,
    infer_is_remote,
    parse_datetime_safe,
)

GREENHOUSE_BOARD_URL = "https://boards-api.greenhouse.io/v1/boards/{board}/jobs"
GREENHOUSE_JOB_URL = "https://boards-api.greenhouse.io/v1/boards/{board}/jobs/{job_id}"


def _format_company(board_token: str) -> str:
    return board_token.replace("-", " ").replace("_", " ").strip().title()


def fetch_greenhouse_jobs(
    board_token: str,
    *,
    limit: int = 50,
    client: httpx.Client | None = None,
) -> list[NormalizedJob]:
    """Fetch public job listings for a Greenhouse board token."""
    token = board_token.strip().strip("/")
    if not token:
        return []

    owns_client = client is None
    http = client or httpx.Client(timeout=15.0, follow_redirects=True)
    try:
        resp = http.get(GREENHOUSE_BOARD_URL.format(board=token), params={"content": "true"})
        resp.raise_for_status()
        payload = resp.json()
    finally:
        if owns_client:
            http.close()

    company_name = _format_company(token)
    results: list[NormalizedJob] = []
    for item in (payload.get("jobs") or [])[:limit]:
        url = (item.get("absolute_url") or "").strip()
        title = (item.get("title") or "").strip()
        if not (url and title):
            continue
        loc = ((item.get("location") or {}).get("name") or "").strip() or None
        desc = html_to_text(item.get("content")) or f"{title} at {company_name}"
        results.append(
            NormalizedJob(
                source="greenhouse",
                external_id=str(item.get("id")) if item.get("id") is not None else None,
                url=url,
                title=title,
                company=company_name,
                location=loc,
                is_remote=infer_is_remote(loc, title, desc),
                description_text=desc,
                posted_at=parse_datetime_safe(item.get("updated_at")),
                raw_payload=item,
            )
        )
    return results


def fetch_single_greenhouse_job(
    board_token: str,
    job_id: str,
    fallback_url: str,
    *,
    client: httpx.Client | None = None,
) -> NormalizedJob:
    """Fetch a single Greenhouse posting cleanly via the public job endpoint."""
    owns_client = client is None
    http = client or httpx.Client(timeout=15.0, follow_redirects=True)
    try:
        resp = http.get(GREENHOUSE_JOB_URL.format(board=board_token, job_id=job_id))
        resp.raise_for_status()
        item = resp.json()
    finally:
        if owns_client:
            http.close()

    company_name = (item.get("company", {}) or {}).get("name") or _format_company(board_token)
    loc = ((item.get("location") or {}).get("name") or "").strip() or None
    title = (item.get("title") or "Untitled Role").strip()
    desc = html_to_text(item.get("content")) or title
    return NormalizedJob(
        source="greenhouse",
        external_id=str(item.get("id") or job_id),
        url=(item.get("absolute_url") or fallback_url).strip(),
        title=title,
        company=company_name,
        location=loc,
        is_remote=infer_is_remote(loc, title, desc),
        description_text=desc,
        posted_at=parse_datetime_safe(item.get("updated_at")),
        raw_payload=item,
        is_manual=True,
    )
