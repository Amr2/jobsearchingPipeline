"""Manual job ingestion from arbitrary URLs (with ATS detection) or pasted JD text."""

from __future__ import annotations

import re
from urllib.parse import urlparse

from bs4 import BeautifulSoup
import httpx

from app.schemas import ManualJobPasteInput
from app.services.ingestion.ashby import fetch_ashby_jobs
from app.services.ingestion.base import NormalizedJob, infer_is_remote
from app.services.ingestion.greenhouse import fetch_single_greenhouse_job
from app.services.ingestion.lever import fetch_single_lever_job

BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
}


def ingest_from_paste(item: ManualJobPasteInput) -> NormalizedJob:
    """Convert pasted job posting input into a NormalizedJob flagged as manual."""
    is_remote = item.is_remote or infer_is_remote(item.location, item.title, item.description_text)
    return NormalizedJob(
        source="manual_paste",
        url=(item.url or "").strip() or "",
        title=item.title.strip(),
        company=item.company.strip(),
        location=item.location.strip() if item.location else None,
        is_remote=is_remote,
        salary_text=item.salary_text.strip() if item.salary_text else None,
        description_text=item.description_text.strip(),
        is_manual=True,
    )


def ingest_from_url(url: str, *, client: httpx.Client | None = None) -> NormalizedJob:
    """Ingest a job posting URL, detecting Greenhouse/Lever/Ashby APIs before HTML fallback."""
    clean_url = url.strip()
    parsed = urlparse(clean_url)
    host = parsed.netloc.lower()
    parts = [p for p in parsed.path.split("/") if p]

    # 1. Greenhouse URL pattern: boards.greenhouse.io/<board>/jobs/<id>
    if "greenhouse.io" in host and len(parts) >= 3 and parts[1] == "jobs":
        return fetch_single_greenhouse_job(parts[0], parts[2], clean_url, client=client)

    # 2. Lever URL pattern: jobs.lever.co/<company>/<uuid>
    if "lever.co" in host and len(parts) >= 2:
        return fetch_single_lever_job(parts[0], parts[1], clean_url, client=client)

    # 3. Ashby URL pattern: jobs.ashbyhq.com/<board>/<uuid>
    if "ashbyhq.com" in host and len(parts) >= 2:
        board = parts[0]
        target_id = parts[1]
        for job in fetch_ashby_jobs(board, limit=100, client=client):
            if job.external_id == target_id or target_id in job.url:
                job.is_manual = True
                return job

    # 4. Generic HTML fetch + BeautifulSoup extraction
    owns_client = client is None
    http = client or httpx.Client(timeout=15.0, follow_redirects=True, headers=BROWSER_HEADERS)
    try:
        resp = http.get(clean_url)
        resp.raise_for_status()
        html_body = resp.text
    finally:
        if owns_client:
            http.close()

    soup = BeautifulSoup(html_body, "lxml")
    for tag in soup(["script", "style", "noscript", "nav", "footer", "header"]):
        tag.decompose()

    title = _extract_meta(soup, "og:title") or (soup.title.string.strip() if soup.title and soup.title.string else "")
    company = _extract_meta(soup, "og:site_name") or _infer_company_from_title_or_host(title, host)

    main_node = (
        soup.find("main")
        or soup.find("article")
        or soup.find(attrs={"class": re.compile(r"job[-_]?desc|description|posting|content", re.I)})
        or soup.body
        or soup
    )
    raw_text = main_node.get_text(separator="\n")
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in raw_text.splitlines()]
    desc = "\n".join(ln for ln in lines if ln).strip()
    if len(desc) < 40:
        raise ValueError(
            f"Fetched page at {clean_url} had too little text (likely JS-rendered). Please paste the JD directly."
        )

    final_title = title.strip() or "Manual Job Posting"
    return NormalizedJob(
        source="manual_url",
        url=clean_url,
        title=final_title[:300],
        company=company[:255],
        is_remote=infer_is_remote(None, final_title, desc),
        description_text=desc,
        is_manual=True,
    )


def _extract_meta(soup: BeautifulSoup, prop: str) -> str:
    tag = soup.find("meta", attrs={"property": prop}) or soup.find("meta", attrs={"name": prop})
    if tag and tag.get("content"):
        return str(tag["content"]).strip()
    return ""


def _infer_company_from_title_or_host(title: str, host: str) -> str:
    for sep in (" at ", " - ", " | "):
        if sep in title:
            candidate = title.split(sep)[-1].strip()
            if 1 <= len(candidate) <= 60:
                return candidate
    cleaned_host = host.replace("www.", "").replace("jobs.", "").replace("careers.", "")
    return cleaned_host.split(".")[0].title() if cleaned_host else "Unknown Company"
