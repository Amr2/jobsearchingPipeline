"""URL canonicalization, SHA-256 deduplication hash, and PostgreSQL upsert."""

from __future__ import annotations

import hashlib
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Job
from app.services.ingestion.base import NormalizedJob
from app.services.network_matcher import normalize_company_name

TRACKING_QUERY_PREFIXES = ("utm_",)
TRACKING_QUERY_KEYS = {"ref", "source", "gh_src", "lever-source", "ashby_jid", "trk", "fbclid", "gclid"}


def canonicalize_url(url: str) -> str:
    """Strip tracking query parameters, fragment, and trailing slash for stable dedupe."""
    raw = (url or "").strip()
    if not raw:
        return ""
    parsed = urlparse(raw)
    filtered_query = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=False)
        if not k.lower().startswith(TRACKING_QUERY_PREFIXES) and k.lower() not in TRACKING_QUERY_KEYS
    ]
    path = parsed.path.rstrip("/") or "/"
    return urlunparse(
        (
            parsed.scheme.lower() or "https",
            parsed.netloc.lower(),
            path,
            "",
            urlencode(sorted(filtered_query)),
            "",
        )
    )


def compute_dedupe_hash(job: NormalizedJob) -> str:
    """Compute stable SHA-256 hash using canonical URL or normalized (company, title, desc)."""
    canon = canonicalize_url(job.url)
    if canon and not canon.startswith("manual://paste"):
        basis = f"url:{canon}"
    else:
        company_norm = normalize_company_name(job.company)
        title_norm = " ".join(job.title.lower().split())
        snippet = " ".join(job.description_text[:200].lower().split())
        basis = f"paste:{company_norm}|{title_norm}|{snippet}"
    return hashlib.sha256(basis.encode("utf-8")).hexdigest()


def upsert_jobs(
    db: Session,
    normalized_jobs: list[NormalizedJob],
    pipeline_run_id: int | None = None,
) -> tuple[list[Job], int, int]:
    """Upsert normalized jobs into PostgreSQL; returns (jobs, newly_inserted, existing_count)."""
    if not normalized_jobs:
        return [], 0, 0

    hash_to_norm: dict[str, NormalizedJob] = {}
    for nj in normalized_jobs:
        h = compute_dedupe_hash(nj)
        if h not in hash_to_norm:
            hash_to_norm[h] = nj

    existing_rows = db.scalars(
        select(Job).where(Job.dedupe_hash.in_(list(hash_to_norm.keys())))
    ).all()
    existing_by_hash = {row.dedupe_hash: row for row in existing_rows}

    result_jobs: list[Job] = []
    inserted = 0
    existing_count = 0

    for h, nj in hash_to_norm.items():
        if h in existing_by_hash:
            job = existing_by_hash[h]
            if nj.description_text and len(nj.description_text) > len(job.description_text or ""):
                job.description_text = nj.description_text
            if nj.is_manual:
                job.is_manual = True
            existing_count += 1
            result_jobs.append(job)
        else:
            canon = canonicalize_url(nj.url) or f"manual://paste/{h[:12]}"
            job = Job(
                pipeline_run_id=pipeline_run_id,
                source=nj.source[:64],
                external_id=nj.external_id[:255] if nj.external_id else None,
                url=(nj.url or canon)[:1000],
                canonical_url=canon[:1000],
                dedupe_hash=h,
                title=nj.title[:300],
                company=nj.company[:255],
                company_normalized=normalize_company_name(nj.company)[:255],
                location=nj.location[:255] if nj.location else None,
                is_remote=nj.is_remote,
                salary_text=nj.salary_text[:255] if nj.salary_text else None,
                description_text=nj.description_text,
                raw_payload=nj.raw_payload,
                is_manual=nj.is_manual,
                posted_at=nj.posted_at,
            )
            db.add(job)
            inserted += 1
            result_jobs.append(job)

    db.commit()
    for job in result_jobs:
        db.refresh(job)
    return result_jobs, inserted, existing_count
