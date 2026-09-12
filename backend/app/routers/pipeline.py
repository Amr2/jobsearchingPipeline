"""Manual pipeline execution, live SSE progress streaming, and cancellation endpoints."""

import asyncio
import json

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.db import SessionLocal, get_db
from app.models import CandidateProfile, PipelineRun, SearchProfile
from app.routers.profiles import get_active_search_profile, get_latest_candidate
from app.schemas import PipelineRunRead, PipelineRunRequest
from app.services.gemini_provider import GeminiProvider, get_gemini_provider
from app.services.pipeline import execute_pipeline_run, request_run_cancel

router = APIRouter(prefix="/api/pipeline", tags=["pipeline"])


def _run_pipeline_background(
    run_id: int,
    payload: PipelineRunRequest,
    gemini: GeminiProvider,
) -> None:
    db = SessionLocal()
    try:
        run = db.get(PipelineRun, run_id)
        if run is not None:
            execute_pipeline_run(db, run, payload, gemini)
    finally:
        db.close()


@router.post("/run", response_model=PipelineRunRead)
def trigger_manual_pipeline(
    payload: PipelineRunRequest,
    background_tasks: BackgroundTasks,
    sync: bool = Query(default=False, description="Run synchronously when true (useful for CLI/tests)"),
    db: Session = Depends(get_db),
    gemini: GeminiProvider = Depends(get_gemini_provider),
) -> PipelineRun:
    """Manually trigger a concurrent job search & ATS CV rating pipeline run."""
    candidate = (
        db.get(CandidateProfile, payload.candidate_profile_id)
        if payload.candidate_profile_id is not None
        else get_latest_candidate(db)
    )
    if candidate is None:
        raise HTTPException(
            status_code=400,
            detail="Candidate CV is required before running the pipeline.",
        )

    search_profile = (
        db.get(SearchProfile, payload.search_profile_id)
        if payload.search_profile_id is not None
        else get_active_search_profile(db, candidate_profile_id=candidate.id)
    )
    if search_profile is None:
        if payload.manual_jobs or payload.manual_urls:
            search_profile = SearchProfile(
                candidate_profile_id=candidate.id,
                name="Manual Job Evaluation",
                sources_config={"remotive": False, "arbeitnow": False, "linkedin": False, "indeed": False},
            )
            db.add(search_profile)
            db.commit()
            db.refresh(search_profile)
        else:
            raise HTTPException(
                status_code=400,
                detail="Desired job preferences (SearchProfile) are required before running the pipeline.",
            )

    run = PipelineRun(
        candidate_profile_id=candidate.id,
        search_profile_id=search_profile.id,
        trigger_type="manual",
        status="pending",
        current_stage="queued",
        stage_logs=[],
        stats={},
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    if sync:
        return execute_pipeline_run(db, run, payload, gemini)

    background_tasks.add_task(_run_pipeline_background, run.id, payload, gemini)
    return run


@router.get("/runs", response_model=list[PipelineRunRead])
def list_pipeline_runs(
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> list[PipelineRun]:
    """List recent manual pipeline execution runs newest first."""
    return list(
        db.scalars(select(PipelineRun).order_by(desc(PipelineRun.started_at)).limit(limit)).all()
    )


@router.get("/runs/{run_id}", response_model=PipelineRunRead)
def get_pipeline_run(
    run_id: int,
    db: Session = Depends(get_db),
) -> PipelineRun:
    """Get live stage progress and summary stats for a pipeline run."""
    run = db.get(PipelineRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Pipeline run not found.")
    return run


@router.post("/runs/{run_id}/cancel")
def cancel_pipeline_run(run_id: int, db: Session = Depends(get_db)) -> dict[str, bool]:
    """Request cancellation of a running manual pipeline."""
    run = db.get(PipelineRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Pipeline run not found.")
    signaled = request_run_cancel(run_id)
    return {"cancelled": signaled}


@router.get("/runs/{run_id}/stream")
async def stream_pipeline_run(
    run_id: int,
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """Server-Sent Events (SSE) stream emitting live PipelineRun progress snapshots."""
    initial = db.get(PipelineRun, run_id)
    if initial is None:
        raise HTTPException(status_code=404, detail="Pipeline run not found.")
    bind = db.get_bind()

    async def _event_gen():
        last_signature = ""
        for _ in range(600):
            with Session(bind=bind, expire_on_commit=False) as poll_db:
                run = poll_db.get(PipelineRun, run_id)
                if run is None:
                    break
                payload_json = PipelineRunRead.model_validate(run).model_dump_json()
                status_now = run.status
            if payload_json != last_signature:
                last_signature = payload_json
                yield f"data: {payload_json}\n\n"
            if status_now not in ("pending", "running"):
                break
            await asyncio.sleep(0.5)

    return StreamingResponse(
        _event_gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
