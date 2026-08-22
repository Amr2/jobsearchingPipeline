"""We Work Remotely public RSS feed connector."""

from __future__ import annotations

from email.utils import parsedate_to_datetime
import xml.etree.ElementTree as ET

import httpx

from app.services.ingestion.base import NormalizedJob, html_to_text

WWR_FEEDS = (
    "https://weworkremotely.com/categories/remote-programming-jobs.rss",
    "https://weworkremotely.com/categories/remote-devops-sysadmin-jobs.rss",
    "https://weworkremotely.com/categories/remote-product-jobs.rss",
    "https://weworkremotely.com/categories/remote-design-jobs.rss",
)


def fetch_weworkremotely_jobs(
    *,
    limit: int = 60,
    client: httpx.Client | None = None,
) -> list[NormalizedJob]:
    """Fetch remote postings from We Work Remotely RSS feeds."""
    owns_client = client is None
    http = client or httpx.Client(
        timeout=15.0,
        follow_redirects=True,
        headers={"User-Agent": "jobsearchingPipeline/1.0"},
    )
    results: list[NormalizedJob] = []
    seen_urls: set[str] = set()
    try:
        for feed_url in WWR_FEEDS:
            try:
                resp = http.get(feed_url)
                resp.raise_for_status()
                root = ET.fromstring(resp.text)
            except Exception:
                continue

            for item in root.findall("./channel/item"):
                raw_title = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or "").strip()
                if not (raw_title and link) or link in seen_urls:
                    continue
                seen_urls.add(link)

                if ":" in raw_title:
                    company, title = [part.strip() for part in raw_title.split(":", 1)]
                else:
                    company, title = "We Work Remotely Employer", raw_title

                region = (item.findtext("region") or "Remote").strip()
                desc = html_to_text(item.findtext("description"))
                if not desc:
                    continue

                pub_raw = (item.findtext("pubDate") or "").strip()
                posted_at = None
                if pub_raw:
                    try:
                        posted_at = parsedate_to_datetime(pub_raw)
                    except Exception:
                        posted_at = None

                results.append(
                    NormalizedJob(
                        source="weworkremotely",
                        external_id=(item.findtext("guid") or "").strip() or None,
                        url=link,
                        title=title,
                        company=company,
                        location=region,
                        is_remote=True,
                        description_text=desc,
                        posted_at=posted_at,
                    )
                )
                if len(results) >= limit:
                    return results
    finally:
        if owns_client:
            http.close()
    return results
