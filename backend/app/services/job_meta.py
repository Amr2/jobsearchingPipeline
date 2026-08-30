"""Defensive metadata and numeric salary extraction from raw job payloads."""

from __future__ import annotations

import re
from typing import Any


def _extract_label(val: Any, max_len: int = 80) -> str | None:
    """Normalize a string or dict/list entry (`label`/`name`/`title`) into a clean label."""
    if val is None:
        return None
    if isinstance(val, list):
        for item in val:
            found = _extract_label(item, max_len=max_len)
            if found:
                return found
        return None
    if isinstance(val, dict):
        for k in ("label", "name", "title", "value"):
            if k in val and val[k]:
                return _extract_label(val[k], max_len=max_len)
        return None
    text = str(val).strip()
    if not text or text.lower() in ("none", "null", "nan", "nat"):
        return None
    return text[:max_len]


def _normalize_job_type(val: Any) -> str | None:
    raw = _extract_label(val, max_len=60)
    if not raw:
        return None
    cleaned = re.sub(r"[_-]+", " ", raw).strip()
    return cleaned.title() if cleaned.islower() or cleaned.isupper() else cleaned


def _collect_tags(raw: dict[str, Any], max_tags: int = 10) -> list[str]:
    seen: set[str] = set()
    tags: list[str] = []
    for key in ("tags", "categories", "jobIndustry", "skills"):
        val = raw.get(key)
        if not val:
            continue
        items = val if isinstance(val, list) else str(val).split(",")
        for entry in items:
            label = _extract_label(entry, max_len=40)
            if not label:
                continue
            low = label.lower()
            if low in seen:
                continue
            seen.add(low)
            tags.append(label)
            if len(tags) >= max_tags:
                return tags
    return tags


def parse_salary_floor(salary_text: str | None) -> float | None:
    """Parse an approximate annual salary floor (USD-equivalent scale) for sorting/filtering."""
    if not salary_text:
        return None
    cleaned = salary_text.strip()
    if not cleaned:
        return None

    low_text = cleaned.lower()
    # Match numbers like 150,000 | 150k | 85.5k | 80
    matches = re.findall(r"(\d[\d,]*(?:\.\d+)?)\s*([km])?", low_text)
    values: list[float] = []
    for num_str, suffix in matches:
        try:
            num = float(num_str.replace(",", ""))
        except ValueError:
            continue
        if num <= 0:
            continue
        if suffix == "k":
            num *= 1000.0
        elif suffix == "m":
            num *= 1_000_000.0
        values.append(num)

    if not values:
        return None

    floor_val = min(values)
    # Detect explicit rate period when small values appear
    if any(tok in low_text for tok in ("/hr", "per hour", "hourly", "(hourly)", "/hour")):
        if floor_val < 1000:
            floor_val *= 2080.0
    elif any(tok in low_text for tok in ("/mo", "per month", "monthly", "(monthly)", "/month")):
        if floor_val < 40000:
            floor_val *= 12.0
    elif any(tok in low_text for tok in ("/wk", "weekly", "(weekly)")):
        if floor_val < 15000:
            floor_val *= 52.0
    elif floor_val < 300:
        # Ambiguous tiny integer (e.g. "$150 - $180" meaning $150k without suffix or hourly)
        # Treat < 300 with k absent cautiously: if <= 200 likely hourly/k ambiguity; keep heuristic clean
        if floor_val <= 150:
            floor_val *= 2080.0

    # Discard implausible noise like years ("2026") only when clearly non-salary? Keep > 1000 filter
    return round(floor_val, 2) if floor_val >= 1000.0 else None


def extract_job_meta(
    raw_payload: Any,
    description_text: str | None = None,
    salary_text: str | None = None,
) -> dict[str, Any]:
    """Safely extract normalized metadata from `Job.raw_payload` and text fields."""
    payload = raw_payload if isinstance(raw_payload, dict) else {}

    job_type = None
    for key in ("job_type", "jobType", "employment_type", "typeOfEmployment", "commitment", "type"):
        job_type = _normalize_job_type(payload.get(key))
        if job_type:
            break

    job_level = None
    for key in ("job_level", "seniority", "experience_level", "experienceLevel", "levels", "level"):
        job_level = _extract_label(payload.get(key), max_len=60)
        if job_level:
            break

    department = None
    for key in ("department", "departments", "category", "categories", "team", "function"):
        department = _extract_label(payload.get(key), max_len=80)
        if department:
            break

    company_industry = None
    for key in ("company_industry", "industry"):
        company_industry = _extract_label(payload.get(key), max_len=80)
        if company_industry:
            break

    tags = _collect_tags(payload, max_tags=10)
    word_count = len((description_text or "").split())

    return {
        "job_type": job_type,
        "job_level": job_level,
        "department": department,
        "tags": tags,
        "company_industry": company_industry,
        "description_word_count": word_count,
        "salary_estimate_annual": parse_salary_floor(salary_text),
    }


def batch_job_enrichments(
    db: Any,
    job_ids: list[int],
    candidate_id: int | None,
) -> tuple[dict[int, Any], dict[int, Any], dict[int, dict[str, Any]]]:
    """Batch-load latest ATSEvaluation, PipelineRunMatch, and artifact flags for `job_ids`."""
    from sqlalchemy import desc, select
    from app.models import ATSEvaluation, PipelineRunMatch, TailoredArtifact

    if not job_ids:
        return {}, {}, {}

    eval_map: dict[int, Any] = {}
    match_map: dict[int, Any] = {}
    artifact_map: dict[int, dict[str, Any]] = {}

    if candidate_id is not None:
        eval_rows = db.scalars(
            select(ATSEvaluation)
            .where(
                ATSEvaluation.job_id.in_(job_ids),
                ATSEvaluation.candidate_profile_id == candidate_id,
            )
            .order_by(desc(ATSEvaluation.created_at), desc(ATSEvaluation.id))
        ).all()
        for ev in eval_rows:
            if ev.job_id not in eval_map:
                eval_map[ev.job_id] = ev

        match_rows = db.scalars(
            select(PipelineRunMatch)
            .where(
                PipelineRunMatch.job_id.in_(job_ids),
                PipelineRunMatch.candidate_profile_id == candidate_id,
            )
            .order_by(desc(PipelineRunMatch.created_at), desc(PipelineRunMatch.id))
        ).all()
        for m in match_rows:
            if m.job_id not in match_map:
                match_map[m.job_id] = m

    art_stmt = select(TailoredArtifact.job_id, TailoredArtifact.artifact_type).where(
        TailoredArtifact.job_id.in_(job_ids)
    )
    if candidate_id is not None:
        art_stmt = art_stmt.where(TailoredArtifact.candidate_profile_id == candidate_id)
    for jid, art_type in db.execute(art_stmt).all():
        entry = artifact_map.setdefault(
            jid, {"count": 0, "has_tailored_resume": False, "has_cover_letter": False}
        )
        entry["count"] += 1
        if art_type == "tailored_resume":
            entry["has_tailored_resume"] = True
        elif art_type == "cover_letter":
            entry["has_cover_letter"] = True

    return eval_map, match_map, artifact_map


def combine_matched_skills(match_row: Any) -> list[str]:
    """Combine deduplicated required + CV matched skill chips from a PipelineRunMatch row."""
    if match_row is None:
        return []
    combined: list[str] = []
    for sk in (match_row.matched_required_skills or []) + (match_row.matched_cv_skills or []):
        if sk not in combined:
            combined.append(sk)
    return combined[:10]
