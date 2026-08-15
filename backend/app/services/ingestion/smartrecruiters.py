"""SmartRecruiters public company postings API connector."""

from __future__ import annotations

import httpx

from app.services.ingestion.base import (
    NormalizedJob,
    html_to_text,
    infer_is_remote,
    parse_datetime_safe,
)

SR_BOARD_URL = "https://api.smartrecruiters.com/v1/companies/{company}/postings"
SR_DETAIL_URL = "https://api.smartrecruiters.com/v1/companies/{company}/postings/{posting_id}"


def fetch_smartrecruiters_jobs(
    company_id: str,
    *,
    limit: int = 20,
    client: httpx.Client | None = None,
) -> list[NormalizedJob]:
    """Fetch public job postings for a SmartRecruiters company identifier."""
    slug = company_id.strip().strip("/")
    if not slug:
        return []

    owns_client = client is None
    http = client or httpx.Client(timeout=15.0, follow_redirects=True)
    try:
        resp = http.get(SR_BOARD_URL.format(company=slug), params={"limit": limit})
        resp.raise_for_status()
        items = resp.json().get("content") or []

        results: list[NormalizedJob] = []
        for item in items[:limit]:
            posting_id = str(item.get("id") or "").strip()
            title = (item.get("name") or "").strip()
            if not (posting_id and title):
                continue
            company_name = ((item.get("company") or {}).get("name") or slug.title()).strip()
            loc_obj = item.get("location") or {}
            loc_parts = [loc_obj.get("city"), loc_obj.get("region"), loc_obj.get("country")]
            location = ", ".join(str(p).strip() for p in loc_parts if p) or None
            is_remote = bool(loc_obj.get("remote"))

            # Fetch full description sections when available
            desc = title
            try:
                d_resp = http.get(SR_DETAIL_URL.format(company=slug, posting_id=posting_id))
                if d_resp.status_code == 200:
                    sections = ((d_resp.json().get("jobAd") or {}).get("sections") or {})
                    parts = []
                    for sec_key in ("companyDescription", "jobDescription", "qualifications", "additionalInformation"):
                        sec = sections.get(sec_key) or {}
                        txt = html_to_text(sec.get("text"))
                        if txt:
                            parts.append(txt)
                    if parts:
                        desc = "\n\n".join(parts)
            except Exception:
                pass

            url = f"https://jobs.smartrecruiters.com/{slug}/{posting_id}"
            results.append(
                NormalizedJob(
                    source="smartrecruiters",
                    external_id=posting_id,
                    url=url,
                    title=title,
                    company=company_name,
                    location=location,
                    is_remote=is_remote or infer_is_remote(location, title, desc),
                    description_text=desc,
                    posted_at=parse_datetime_safe(item.get("releasedDate")),
                    raw_payload=item,
                )
            )
    finally:
        if owns_client:
            http.close()
    return results
