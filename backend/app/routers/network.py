"""LinkedIn Connections.csv import and warm company matching endpoints."""

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import ATSEvaluation, Job, NetworkContact
from app.routers.profiles import get_latest_candidate
from app.schemas import NetworkContactRead, NetworkMatchItem
from app.services.network_matcher import (
    build_company_contact_map,
    count_warm_contacts_for_job,
    parse_linkedin_connections_csv,
    replace_candidate_contacts,
)

router = APIRouter(prefix="/api/network", tags=["network"])


@router.get("/contacts", response_model=list[NetworkContactRead])
def list_network_contacts(db: Session = Depends(get_db)) -> list[NetworkContact]:
    """List saved LinkedIn contacts for the active candidate."""
    candidate = get_latest_candidate(db)
    if candidate is None:
        return []
    return list(
        db.scalars(
            select(NetworkContact)
            .where(NetworkContact.candidate_profile_id == candidate.id)
            .order_by(NetworkContact.company, NetworkContact.last_name)
        ).all()
    )


@router.post("/import-csv")
async def import_linkedin_csv(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> dict:
    """Import a LinkedIn Connections.csv export into PostgreSQL."""
    candidate = get_latest_candidate(db)
    if candidate is None:
        raise HTTPException(status_code=400, detail="Save your CV profile before importing contacts.")

    raw_bytes = await file.read()
    csv_text = raw_bytes.decode("utf-8", errors="replace")
    try:
        parsed_rows = parse_linkedin_connections_csv(csv_text)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    count = replace_candidate_contacts(db, candidate.id, parsed_rows)
    return {"imported_count": count}


@router.get("/matches", response_model=list[NetworkMatchItem])
def list_network_matches(db: Session = Depends(get_db)) -> list[NetworkMatchItem]:
    """Cross-reference saved LinkedIn contacts against all ingested jobs."""
    candidate = get_latest_candidate(db)
    if candidate is None:
        return []
    contact_map = build_company_contact_map(db, candidate.id)
    if not contact_map:
        return []

    jobs = list(db.scalars(select(Job).order_by(desc(Job.created_at))).all())
    matches: list[NetworkMatchItem] = []
    for job in jobs:
        matched_contacts = count_warm_contacts_for_job(job, contact_map)
        if not matched_contacts:
            continue
        ev = db.scalar(
            select(ATSEvaluation)
            .where(
                ATSEvaluation.job_id == job.id,
                ATSEvaluation.candidate_profile_id == candidate.id,
            )
            .order_by(desc(ATSEvaluation.created_at))
            .limit(1)
        )
        matches.append(
            NetworkMatchItem(
                job_id=job.id,
                job_title=job.title,
                company=job.company,
                job_url=job.url,
                overall_score=ev.overall_score if ev else None,
                contacts=[NetworkContactRead.model_validate(c) for c in matched_contacts],
            )
        )
    return matches
