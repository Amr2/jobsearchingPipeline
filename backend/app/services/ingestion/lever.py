"""Lever public postings API connector."""

from __future__ import annotations

import httpx

from app.services.ingestion.base import (
    NormalizedJob,
    html_to_text,
    infer_is_remote,
    parse_datetime_safe,
)

LEVER_POSTINGS_URL = "https://api.lever.co/v0/postings/{company}"
LEVER_SINGLE_URL = "https://api.lever.co/v0/postings/{company}/{job_id}"


def _lever_item_to_normalized(item: dict, company_handle: str, is_manual: bool = False) -> NormalizedJob | None:
    url = (item.get("hostedUrl") or item.get("applyUrl") or "").strip()
    title = (item.get("text") or "").strip()
    if not (url and title):
        return None
    categories = item.get("categories") or {}
    loc = (categories.get("location") or "").strip() or None
    parts: list[str] = []
    if item.get("descriptionPlain"):
        parts.append(str(item["descriptionPlain"]).strip())
    elif item.get("description"):
        parts.append(html_to_text(item["description"]))
    for lst in item.get("lists") or []:
        heading = (lst.get("text") or "").strip()
        content = html_to_text(lst.get("content"))
        if heading:
            parts.append(heading)
        if content:
            parts.append(content)
    if item.get("additionalPlain"):
        parts.append(str(item["additionalPlain"]).strip())
    desc = "\n\n".join(p for p in parts if p).strip() or title
    workplace = (item.get("workplaceType") or "").lower()
    is_remote = workplace == "remote" or infer_is_remote(loc, title, desc)
    company_name = company_handle.replace("-", " ").replace("_", " ").strip().title()
    return NormalizedJob(
        source="lever",
        external_id=str(item.get("id")) if item.get("id") else None,
        url=url,
        title=title,
        company=company_name,
        location=loc,
        is_remote=is_remote,
        description_text=desc,
        posted_at=parse_datetime_safe(item.get("createdAt")),
        raw_payload=item,
        is_manual=is_manual,
    )


def fetch_lever_jobs(
    company_handle: str,
    *,
    limit: int = 50,
    client: httpx.Client | None = None,
) -> list[NormalizedJob]:
    """Fetch public job listings for a Lever company handle."""
    handle = company_handle.strip().strip("/")
    if not handle:
        return []
    owns_client = client is None
    http = client or httpx.Client(timeout=15.0, follow_redirects=True)
    try:
        resp = http.get(LEVER_POSTINGS_URL.format(company=handle), params={"mode": "json"})
        resp.raise_for_status()
        payload = resp.json()
    finally:
        if owns_client:
            http.close()

    results: list[NormalizedJob] = []
    for item in (payload if isinstance(payload, list) else [])[:limit]:
        norm = _lever_item_to_normalized(item, handle)
        if norm:
            results.append(norm)
    return results


def fetch_single_lever_job(
    company_handle: str,
    job_id: str,
    fallback_url: str,
    *,
    client: httpx.Client | None = None,
) -> NormalizedJob:
    """Fetch a single Lever posting via the public postings API."""
    owns_client = client is None
    http = client or httpx.Client(timeout=15.0, follow_redirects=True)
    try:
        resp = http.get(LEVER_SINGLE_URL.format(company=company_handle, job_id=job_id))
        resp.raise_for_status()
        item = resp.json()
    finally:
        if owns_client:
            http.close()

    norm = _lever_item_to_normalized(item, company_handle, is_manual=True)
    if norm:
        if not norm.url:
            norm.url = fallback_url
        return norm
    return NormalizedJob(
        source="lever",
        external_id=job_id,
        url=fallback_url,
        title="Lever Job Posting",
        company=company_handle.title(),
        description_text=fallback_url,
        is_manual=True,
    )
