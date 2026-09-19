"""Tailored resume (Markdown or LaTeX) and cover letter generation endpoints."""

from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import ATSEvaluation, Application, Job, TailoredArtifact
from app.routers.profiles import get_latest_candidate
from app.schemas import TailoredArtifactRead, TailorResumeRequest
from app.services.gemini_provider import (
    GeminiAPIError,
    GeminiConfigError,
    GeminiProvider,
    get_gemini_provider,
)

router = APIRouter(prefix="/api/jobs", tags=["artifacts"])


def _get_job_and_candidate(db: Session, job_id: int):
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    candidate = get_latest_candidate(db)
    if candidate is None:
        raise HTTPException(status_code=400, detail="Candidate CV is required first.")
    latest_eval = db.scalar(
        select(ATSEvaluation)
        .where(
            ATSEvaluation.job_id == job.id,
            ATSEvaluation.candidate_profile_id == candidate.id,
        )
        .order_by(desc(ATSEvaluation.created_at))
        .limit(1)
    )
    return job, candidate, latest_eval


def _eval_to_dict(ev: ATSEvaluation | None) -> dict | None:
    if ev is None:
        return None
    return {
        "overall_score": ev.overall_score,
        "recommendation": ev.recommendation,
        "matched_keywords": ev.matched_keywords,
        "missing_keywords": ev.missing_keywords,
        "strengths": ev.strengths,
        "gaps": ev.gaps,
        "suggestions": ev.suggestions,
    }


def _bump_application_to_tailored(db: Session, candidate_id: int, job_id: int) -> None:
    app_row = db.scalar(
        select(Application).where(
            Application.candidate_profile_id == candidate_id,
            Application.job_id == job_id,
        )
    )
    if app_row is None:
        db.add(Application(candidate_profile_id=candidate_id, job_id=job_id, status="tailored"))
    elif app_row.status in ("discovered", "shortlisted"):
        app_row.status = "tailored"


@router.get("/{job_id}/artifacts", response_model=list[TailoredArtifactRead])
def list_job_artifacts(job_id: int, db: Session = Depends(get_db)) -> list[TailoredArtifact]:
    """List all tailored resumes and cover letters saved for a job."""
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    return list(
        db.scalars(
            select(TailoredArtifact)
            .where(TailoredArtifact.job_id == job.id)
            .order_by(desc(TailoredArtifact.created_at))
        ).all()
    )


@router.post("/{job_id}/tailor-resume", response_model=TailoredArtifactRead)
def generate_tailored_resume(
    job_id: int,
    payload: TailorResumeRequest | None = Body(default=None),
    db: Session = Depends(get_db),
    provider: GeminiProvider = Depends(get_gemini_provider),
) -> TailoredArtifact:
    """Generate a tailored ATS-aligned resume (Markdown or LaTeX .tex) via active provider."""
    job, candidate, latest_eval = _get_job_and_candidate(db, job_id)
    requested = payload.output_format if payload else "auto"
    resolved_format = (
        "latex" if (requested == "latex" or (requested == "auto" and candidate.cv_format == "latex")) else "markdown"
    )
    try:
        result = provider.tailor_resume(
            raw_cv_text=candidate.raw_cv_text,
            work_history_notes=candidate.work_history_notes,
            job_title=job.title,
            company=job.company,
            description_text=job.description_text,
            ats_evaluation=_eval_to_dict(latest_eval),
            output_format=resolved_format,
            raw_cv_source=candidate.raw_cv_source,
        )
    except GeminiConfigError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except GeminiAPIError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    active_pid = getattr(provider, "active_provider_id", "gemini_api")
    artifact = TailoredArtifact(
        candidate_profile_id=candidate.id,
        job_id=job.id,
        ats_evaluation_id=latest_eval.id if latest_eval else None,
        artifact_type="tailored_resume",
        content_markdown=result.tailored_resume_markdown,
        change_summary=result.change_summary,
        metadata_json={
            "output_format": resolved_format,
            "unverified_or_missing_keywords": result.unverified_or_missing_keywords,
        },
        model_used=f"{active_pid}:{provider.model}",
    )
    db.add(artifact)
    _bump_application_to_tailored(db, candidate.id, job.id)
    db.commit()
    db.refresh(artifact)
    return artifact


@router.post("/{job_id}/cover-letter", response_model=TailoredArtifactRead)
def generate_cover_letter(
    job_id: int,
    db: Session = Depends(get_db),
    provider: GeminiProvider = Depends(get_gemini_provider),
) -> TailoredArtifact:
    """Generate a factual, tailored cover letter for a job posting via active provider."""
    job, candidate, latest_eval = _get_job_and_candidate(db, job_id)
    latest_resume = db.scalar(
        select(TailoredArtifact)
        .where(
            TailoredArtifact.job_id == job.id,
            TailoredArtifact.candidate_profile_id == candidate.id,
            TailoredArtifact.artifact_type == "tailored_resume",
        )
        .order_by(desc(TailoredArtifact.created_at))
        .limit(1)
    )
    try:
        result = provider.generate_cover_letter(
            raw_cv_text=candidate.raw_cv_text,
            work_history_notes=candidate.work_history_notes,
            tailored_resume_markdown=latest_resume.content_markdown if latest_resume else None,
            job_title=job.title,
            company=job.company,
            description_text=job.description_text,
            ats_evaluation=_eval_to_dict(latest_eval),
        )
    except GeminiConfigError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except GeminiAPIError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    active_pid = getattr(provider, "active_provider_id", "gemini_api")
    artifact = TailoredArtifact(
        candidate_profile_id=candidate.id,
        job_id=job.id,
        ats_evaluation_id=latest_eval.id if latest_eval else None,
        artifact_type="cover_letter",
        content_markdown=result.cover_letter_markdown,
        change_summary="Highlighted verified achievements: " + "; ".join(result.highlighted_achievements),
        metadata_json={"highlighted_achievements": result.highlighted_achievements},
        model_used=f"{active_pid}:{provider.model}",
    )
    db.add(artifact)
    _bump_application_to_tailored(db, candidate.id, job.id)
    db.commit()
    db.refresh(artifact)
    return artifact
