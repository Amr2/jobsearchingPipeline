"""Jobs listing (matched vs cached archive scopes), counts, manual job addition, and ATS evaluation."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import (
    ATSEvaluation,
    Application,
    CandidateProfile,
    Job,
    PipelineRunMatch,
    SearchProfile,
    TailoredArtifact,
)
from app.routers.profiles import get_active_search_profile, get_latest_candidate
from app.schemas import (
    ATSEvaluationRead,
    JobDetailResponse,
    JobListItem,
    JobMetaSummary,
    JobsCountsResponse,
    ManualJobRequest,
)
from app.services.gemini_provider import (
    GeminiAPIError,
    GeminiConfigError,
    GeminiProvider,
    get_gemini_provider,
)
from app.services.ingestion.dedup import upsert_jobs
from app.services.ingestion.manual import ingest_from_paste, ingest_from_url
from app.services.job_meta import (
    batch_job_enrichments,
    combine_matched_skills,
    extract_job_meta,
)
from app.services.network_matcher import (
    build_company_contact_map,
    count_warm_contacts_for_job,
    find_contacts_for_company,
)
from app.services.pipeline import evaluate_single_job

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


_REC_ORDER = {"strong_apply": 4, "apply": 3, "stretch": 2, "skip": 1}
_STATUS_ORDER = {
    "discovered": 1,
    "shortlisted": 2,
    "tailored": 3,
    "applied": 4,
    "interviewing": 5,
    "offer": 6,
    "rejected": 7,
}


def _job_sort_key(item: JobListItem, sort_by: str):
    ev = item.latest_evaluation
    if sort_by == "ats_keyword_score":
        return ev.ats_keyword_score if ev else None
    if sort_by == "skills_match_score":
        return ev.skills_match_score if ev else None
    if sort_by == "experience_match_score":
        return ev.experience_match_score if ev else None
    if sort_by == "ats_readability_score":
        return ev.ats_readability_score if ev else None
    if sort_by == "match_score":
        return item.match_score
    if sort_by == "title":
        return item.title.lower()
    if sort_by == "company":
        return item.company.lower()
    if sort_by == "source":
        return item.source.lower()
    if sort_by == "location":
        return item.location.lower() if item.location else None
    if sort_by == "is_remote":
        return 1 if item.is_remote else 0
    if sort_by == "salary":
        return item.meta.salary_estimate_annual
    if sort_by == "recommendation":
        return _REC_ORDER.get(ev.recommendation, 0) if ev else None
    if sort_by == "warm_contacts_count":
        return item.warm_contacts_count
    if sort_by == "artifacts_count":
        return item.artifacts_count
    if sort_by == "application_status":
        return _STATUS_ORDER.get(item.application_status or "", 0) if item.application_status else None
    if sort_by == "posted_at":
        return item.posted_at.timestamp() if item.posted_at else None
    if sort_by == "created_at":
        return item.created_at.timestamp() if item.created_at else None
    if sort_by == "applied_at":
        return item.applied_at.timestamp() if item.applied_at else None
    if sort_by == "follow_up_at":
        return item.follow_up_at.timestamp() if item.follow_up_at else None
    if sort_by == "pipeline_run_id":
        return item.pipeline_run_id
    if sort_by == "id":
        return item.id
    # Default: overall_score
    return ev.overall_score if ev else None


def _sort_job_items(items: list[JobListItem], sort_by: str, sort_dir: Literal["asc", "desc"]) -> list[JobListItem]:
    """Null-safe sort keeping missing values at the bottom in both ascending and descending order."""
    reverse = sort_dir == "desc"
    present: list[tuple[object, float, int, JobListItem]] = []
    missing: list[tuple[float, int, JobListItem]] = []
    for item in items:
        key_val = _job_sort_key(item, sort_by)
        fallback_match = item.match_score if item.match_score is not None else -1.0
        if key_val is None or key_val == "":
            missing.append((fallback_match, item.id, item))
        else:
            present.append((key_val, fallback_match, item.id, item))

    present.sort(key=lambda t: (t[0], t[1], t[2]), reverse=reverse)
    missing.sort(key=lambda t: (t[0], t[1]), reverse=True)
    return [t[3] for t in present] + [t[2] for t in missing]


def _latest_eval_for_job(db: Session, job_id: int, candidate_id: int | None) -> ATSEvaluation | None:
    stmt = select(ATSEvaluation).where(ATSEvaluation.job_id == job_id)
    if candidate_id is not None:
        stmt = stmt.where(ATSEvaluation.candidate_profile_id == candidate_id)
    return db.scalar(stmt.order_by(desc(ATSEvaluation.created_at)).limit(1))


def _latest_match_for_job(db: Session, job_id: int, candidate_id: int | None) -> PipelineRunMatch | None:
    if candidate_id is None:
        return None
    return db.scalar(
        select(PipelineRunMatch)
        .where(
            PipelineRunMatch.job_id == job_id,
            PipelineRunMatch.candidate_profile_id == candidate_id,
        )
        .order_by(desc(PipelineRunMatch.created_at))
        .limit(1)
    )


def _matched_job_ids_for_candidate(db: Session, candidate_id: int | None) -> set[int]:
    if candidate_id is None:
        return set()
    eval_ids = set(
        db.scalars(
            select(ATSEvaluation.job_id).where(ATSEvaluation.candidate_profile_id == candidate_id)
        ).all()
    )
    match_ids = set(
        db.scalars(
            select(PipelineRunMatch.job_id).where(PipelineRunMatch.candidate_profile_id == candidate_id)
        ).all()
    )
    manual_ids = set(db.scalars(select(Job.id).where(Job.is_manual.is_(True))).all())
    return eval_ids | match_ids | manual_ids


@router.get("/counts", response_model=JobsCountsResponse)
def get_job_counts(db: Session = Depends(get_db)) -> JobsCountsResponse:
    """Return exact counts for matched/evaluated jobs vs full archived DB pool."""
    candidate = get_latest_candidate(db)
    candidate_id = candidate.id if candidate else None

    archived_total = int(db.scalar(select(func.count(Job.id))) or 0)
    matched_ids = _matched_job_ids_for_candidate(db, candidate_id)
    evaluated_count = 0
    if candidate_id is not None:
        evaluated_count = int(
            db.scalar(
                select(func.count(func.distinct(ATSEvaluation.job_id))).where(
                    ATSEvaluation.candidate_profile_id == candidate_id
                )
            )
            or 0
        )

    return JobsCountsResponse(
        matched_count=len(matched_ids),
        evaluated_count=evaluated_count,
        archived_total=archived_total,
    )


@router.get("", response_model=list[JobListItem])
def list_jobs(
    scope: Literal["matched", "all_cached"] = Query(default="matched"),
    min_score: float | None = Query(default=None, ge=0.0, le=100.0),
    max_score: float | None = Query(default=None, ge=0.0, le=100.0),
    recommendation: str | None = Query(default=None),
    source: str | None = Query(default=None),
    is_remote: bool | None = Query(default=None),
    is_manual: bool | None = Query(default=None),
    application_status: str | None = Query(default=None),
    has_warm_contacts: bool | None = Query(default=None),
    has_artifacts: bool | None = Query(default=None),
    has_salary: bool | None = Query(default=None),
    rated_only: bool | None = Query(default=None),
    q: str | None = Query(default=None),
    sort_by: str = Query(default="overall_score"),
    sort_dir: Literal["asc", "desc"] = Query(default="desc"),
    limit: int = Query(default=1000, ge=1, le=5000),
    db: Session = Depends(get_db),
) -> list[JobListItem]:
    """List matched/evaluated jobs (default) or the full PostgreSQL cached archive."""
    candidate = get_latest_candidate(db)
    candidate_id = candidate.id if candidate else None

    stmt = select(Job)
    if scope == "matched":
        matched_ids = _matched_job_ids_for_candidate(db, candidate_id)
        if not matched_ids:
            return []
        stmt = stmt.where(Job.id.in_(list(matched_ids)))

    if source:
        stmt = stmt.where(Job.source == source)
    if is_remote is not None:
        stmt = stmt.where(Job.is_remote.is_(is_remote))
    if is_manual is not None:
        stmt = stmt.where(Job.is_manual.is_(is_manual))
    if q and q.strip():
        like = f"%{q.strip()}%"
        stmt = stmt.where(
            Job.title.ilike(like)
            | Job.company.ilike(like)
            | Job.description_text.ilike(like)
            | Job.location.ilike(like)
            | Job.source.ilike(like)
        )
    jobs = list(db.scalars(stmt.order_by(desc(Job.created_at)).limit(limit)).all())
    if not jobs:
        return []

    job_ids = [j.id for j in jobs]
    eval_map, match_map, artifact_map = batch_job_enrichments(db, job_ids, candidate_id)
    contact_map = build_company_contact_map(db, candidate_id) if candidate_id else {}

    apps_by_job: dict[int, Application] = {}
    if candidate_id:
        for app_row in db.scalars(
            select(Application).where(
                Application.candidate_profile_id == candidate_id,
                Application.job_id.in_(job_ids),
            )
        ).all():
            apps_by_job[app_row.job_id] = app_row

    items: list[JobListItem] = []
    for job in jobs:
        ev = eval_map.get(job.id)
        m_row = match_map.get(job.id)
        app_row = apps_by_job.get(job.id)
        art_info = artifact_map.get(job.id, {})
        artifacts_count = int(art_info.get("count", 0))
        warm_count = ev.warm_contacts_count if ev else len(count_warm_contacts_for_job(job, contact_map))

        if rated_only is True and ev is None:
            continue
        if rated_only is False and ev is not None:
            continue
        if min_score is not None and (ev is None or ev.overall_score < min_score):
            continue
        if max_score is not None and (ev is None or ev.overall_score > max_score):
            continue
        if recommendation and (ev is None or ev.recommendation != recommendation):
            continue
        if application_status:
            if application_status == "untracked" and app_row is not None:
                continue
            if application_status != "untracked" and (app_row is None or app_row.status != application_status):
                continue
        if has_warm_contacts is True and warm_count <= 0:
            continue
        if has_warm_contacts is False and warm_count > 0:
            continue
        if has_artifacts is True and artifacts_count <= 0:
            continue
        if has_artifacts is False and artifacts_count > 0:
            continue
        if has_salary is True and not (job.salary_text and job.salary_text.strip()):
            continue
        if has_salary is False and bool(job.salary_text and job.salary_text.strip()):
            continue

        meta = JobMetaSummary(
            **extract_job_meta(job.raw_payload, job.description_text, job.salary_text)
        )

        items.append(
            JobListItem(
                id=job.id,
                source=job.source,
                url=job.url,
                title=job.title,
                company=job.company,
                location=job.location,
                is_remote=job.is_remote,
                salary_text=job.salary_text,
                is_manual=job.is_manual,
                posted_at=job.posted_at,
                created_at=job.created_at,
                latest_evaluation=ATSEvaluationRead.model_validate(ev) if ev else None,
                application_status=app_row.status if app_row else None,
                warm_contacts_count=warm_count,
                artifacts_count=artifacts_count,
                match_score=m_row.relevance_score if m_row else None,
                match_status=m_row.status if m_row else None,
                matched_skills=combine_matched_skills(m_row),
                pipeline_run_id=job.pipeline_run_id,
                external_id=job.external_id,
                application_notes=app_row.notes if app_row else None,
                applied_at=app_row.applied_at if app_row else None,
                follow_up_at=app_row.follow_up_at if app_row else None,
                application_updated_at=app_row.updated_at if app_row else None,
                has_tailored_resume=bool(art_info.get("has_tailored_resume", False)),
                has_cover_letter=bool(art_info.get("has_cover_letter", False)),
                matched_role_terms=list(m_row.matched_role_terms or []) if m_row else [],
                meta=meta,
            )
        )

    return _sort_job_items(items, sort_by=sort_by, sort_dir=sort_dir)


@router.get("/{job_id}", response_model=JobDetailResponse)
def get_job_detail(job_id: int, db: Session = Depends(get_db)) -> JobDetailResponse:
    """Return full job posting, latest ATS breakdown, artifacts, tracker, and warm contacts."""
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    candidate = get_latest_candidate(db)
    candidate_id = candidate.id if candidate else None
    ev = _latest_eval_for_job(db, job.id, candidate_id)

    artifacts = list(
        db.scalars(
            select(TailoredArtifact)
            .where(TailoredArtifact.job_id == job.id)
            .order_by(desc(TailoredArtifact.created_at))
        ).all()
    )
    app_row = (
        db.scalar(
            select(Application).where(
                Application.job_id == job.id,
                Application.candidate_profile_id == candidate_id,
            )
        )
        if candidate_id
        else None
    )
    contacts = find_contacts_for_company(db, candidate_id, job.company) if candidate_id else []
    return JobDetailResponse(
        id=job.id,
        pipeline_run_id=job.pipeline_run_id,
        source=job.source,
        external_id=job.external_id,
        url=job.url,
        canonical_url=job.canonical_url,
        title=job.title,
        company=job.company,
        location=job.location,
        is_remote=job.is_remote,
        salary_text=job.salary_text,
        description_text=job.description_text,
        is_manual=job.is_manual,
        posted_at=job.posted_at,
        created_at=job.created_at,
        latest_evaluation=ATSEvaluationRead.model_validate(ev) if ev else None,
        artifacts=artifacts,
        application=app_row,
        warm_contacts=contacts,
    )


@router.post("/manual", response_model=JobDetailResponse)
def add_manual_job(
    payload: ManualJobRequest,
    db: Session = Depends(get_db),
    gemini: GeminiProvider = Depends(get_gemini_provider),
) -> JobDetailResponse:
    """Ingest a wanted job by URL or pasted JD, and optionally run ATS rating immediately."""
    if not payload.url and not payload.paste:
        raise HTTPException(status_code=400, detail="Provide either a job 'url' or 'paste' payload.")

    try:
        if payload.paste is not None:
            norm = ingest_from_paste(payload.paste)
        else:
            norm = ingest_from_url(payload.url or "")
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not ingest job: {exc}") from exc

    jobs, _new, _existing = upsert_jobs(db, [norm])
    job = jobs[0]

    if payload.evaluate_immediately:
        candidate = (
            db.get(CandidateProfile, payload.candidate_profile_id)
            if payload.candidate_profile_id is not None
            else get_latest_candidate(db)
        )
        if candidate is None:
            raise HTTPException(
                status_code=400,
                detail="Candidate CV is required to run immediate ATS evaluation.",
            )
        search_profile = (
            db.get(SearchProfile, payload.search_profile_id)
            if payload.search_profile_id is not None
            else get_active_search_profile(db, candidate_profile_id=candidate.id)
        )
        try:
            evaluate_single_job(
                db,
                candidate=candidate,
                search_profile=search_profile,
                job=job,
                gemini_provider=gemini,
            )
        except GeminiConfigError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except GeminiAPIError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

    return get_job_detail(job.id, db)


@router.post("/{job_id}/evaluate", response_model=ATSEvaluationRead)
def evaluate_job_ats_endpoint(
    job_id: int,
    db: Session = Depends(get_db),
    gemini: GeminiProvider = Depends(get_gemini_provider),
) -> ATSEvaluation:
    """Run or re-run ATS CV evaluation on a stored job posting."""
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    candidate = get_latest_candidate(db)
    if candidate is None:
        raise HTTPException(status_code=400, detail="Upload or paste your CV first.")
    search_profile = get_active_search_profile(db, candidate_profile_id=candidate.id)
    try:
        return evaluate_single_job(
            db,
            candidate=candidate,
            search_profile=search_profile,
            job=job,
            gemini_provider=gemini,
        )
    except GeminiConfigError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except GeminiAPIError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.delete("/{job_id}")
def delete_job(job_id: int, db: Session = Depends(get_db)) -> dict[str, bool]:
    """Delete a job posting and its cascading evaluations/artifacts/applications."""
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    db.delete(job)
    db.commit()
    return {"deleted": True}
