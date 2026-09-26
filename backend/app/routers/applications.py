"""Application tracker CRUD and CSV export endpoints."""

import csv
from datetime import datetime, timezone
from io import StringIO

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Application, Job
from app.routers.profiles import get_latest_candidate
from app.schemas import (
    ATSEvaluationRead,
    ApplicationRead,
    ApplicationUpdate,
    ApplicationWithJob,
    JobMetaSummary,
)
from app.services.job_meta import (
    batch_job_enrichments,
    combine_matched_skills,
    extract_job_meta,
)
from app.services.network_matcher import build_company_contact_map, count_warm_contacts_for_job

router = APIRouter(prefix="/api/applications", tags=["applications"])


@router.get("", response_model=list[ApplicationWithJob])
def list_applications(db: Session = Depends(get_db)) -> list[ApplicationWithJob]:
    """List all tracked applications joined with enriched job info, ATS scores, and metadata."""
    candidate = get_latest_candidate(db)
    if candidate is None:
        return []

    apps = list(
        db.scalars(
            select(Application)
            .where(Application.candidate_profile_id == candidate.id)
            .order_by(desc(Application.updated_at))
        ).all()
    )
    if not apps:
        return []

    job_ids = [app_row.job_id for app_row in apps]
    jobs_by_id: dict[int, Job] = {
        j.id: j for j in db.scalars(select(Job).where(Job.id.in_(job_ids))).all()
    }
    eval_map, match_map, artifact_map = batch_job_enrichments(db, job_ids, candidate.id)
    contact_map = build_company_contact_map(db, candidate.id)

    results: list[ApplicationWithJob] = []
    for app_row in apps:
        job = jobs_by_id.get(app_row.job_id)
        if job is None:
            continue
        ev = eval_map.get(job.id)
        m_row = match_map.get(job.id)
        art_info = artifact_map.get(job.id, {})
        warm_count = ev.warm_contacts_count if ev else len(count_warm_contacts_for_job(job, contact_map))
        meta = JobMetaSummary(
            **extract_job_meta(job.raw_payload, job.description_text, job.salary_text)
        )

        results.append(
            ApplicationWithJob(
                application=ApplicationRead.model_validate(app_row),
                job_title=job.title,
                company=job.company,
                location=job.location,
                job_url=job.url,
                overall_score=ev.overall_score if ev else None,
                recommendation=ev.recommendation if ev else None,
                source=job.source,
                is_remote=job.is_remote,
                is_manual=job.is_manual,
                salary_text=job.salary_text,
                pipeline_run_id=job.pipeline_run_id,
                external_id=job.external_id,
                posted_at=job.posted_at,
                job_created_at=job.created_at,
                latest_evaluation=ATSEvaluationRead.model_validate(ev) if ev else None,
                warm_contacts_count=warm_count,
                artifacts_count=int(art_info.get("count", 0)),
                has_tailored_resume=bool(art_info.get("has_tailored_resume", False)),
                has_cover_letter=bool(art_info.get("has_cover_letter", False)),
                match_score=m_row.relevance_score if m_row else None,
                match_status=m_row.status if m_row else None,
                matched_skills=combine_matched_skills(m_row),
                matched_role_terms=list(m_row.matched_role_terms or []) if m_row else [],
                meta=meta,
            )
        )
    return results


@router.patch("/{job_id}", response_model=ApplicationRead)
def update_application(
    job_id: int,
    payload: ApplicationUpdate,
    db: Session = Depends(get_db),
) -> Application:
    """Create or update tracker stage, notes, and follow-up date for a job."""
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    candidate = get_latest_candidate(db)
    if candidate is None:
        raise HTTPException(status_code=400, detail="Candidate CV profile is required.")

    app_row = db.scalar(
        select(Application).where(
            Application.candidate_profile_id == candidate.id,
            Application.job_id == job.id,
        )
    )
    if app_row is None:
        app_row = Application(
            candidate_profile_id=candidate.id,
            job_id=job.id,
            status=payload.status,
            notes=payload.notes,
            follow_up_at=payload.follow_up_at,
        )
        db.add(app_row)
    else:
        app_row.status = payload.status
        if "notes" in payload.model_fields_set:
            app_row.notes = payload.notes
        if "follow_up_at" in payload.model_fields_set:
            app_row.follow_up_at = payload.follow_up_at

    if payload.status == "applied" and app_row.applied_at is None:
        app_row.applied_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(app_row)
    return app_row


@router.get("/export.csv")
def export_applications_csv(db: Session = Depends(get_db)) -> Response:
    """Export tracked applications and ATS scores as a downloadable CSV file."""
    rows = list_applications(db)
    buf = StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "Job ID",
            "Title",
            "Company",
            "Location",
            "Source",
            "Remote",
            "Salary",
            "Status",
            "ATS Overall Score",
            "ATS Keyword %",
            "Skills Match %",
            "Experience Match %",
            "Recommendation",
            "Warm Contacts",
            "Applied At",
            "Follow-Up At",
            "Notes",
            "URL",
        ]
    )
    for item in rows:
        app = item.application
        ev = item.latest_evaluation
        writer.writerow(
            [
                app.job_id,
                item.job_title,
                item.company,
                item.location or "",
                item.source,
                "Yes" if item.is_remote else "No",
                item.salary_text or "",
                app.status,
                item.overall_score if item.overall_score is not None else "",
                ev.ats_keyword_score if ev else "",
                ev.skills_match_score if ev else "",
                ev.experience_match_score if ev else "",
                item.recommendation or "",
                item.warm_contacts_count,
                app.applied_at.isoformat() if app.applied_at else "",
                app.follow_up_at.isoformat() if app.follow_up_at else "",
                app.notes or "",
                item.job_url,
            ]
        )
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="jobsearch-applications.csv"'},
    )
