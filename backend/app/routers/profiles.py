"""Candidate CV profile (PDF, DOCX, LaTeX, MD, TXT) and SearchProfile endpoints."""

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import CandidateProfile, SearchProfile
from app.schemas import (
    CandidateProfileRead,
    CandidateProfileUpsert,
    SearchProfileRead,
    SearchProfileUpsert,
)
from app.services.cv_parser import (
    CVExtractionError,
    extract_cv_upload,
    extract_latex_text,
    is_latex_content,
)
from app.services.gemini_provider import (
    GeminiAPIError,
    GeminiConfigError,
    GeminiProvider,
    get_gemini_provider,
)

router = APIRouter(prefix="/api/profiles", tags=["profiles"])


def get_latest_candidate(db: Session) -> CandidateProfile | None:
    """Fetch most recently updated CandidateProfile."""
    return db.scalar(select(CandidateProfile).order_by(desc(CandidateProfile.updated_at)).limit(1))


def get_active_search_profile(
    db: Session,
    candidate_profile_id: int | None = None,
) -> SearchProfile | None:
    """Fetch active SearchProfile, optionally scoped to a candidate."""
    stmt = select(SearchProfile).where(SearchProfile.is_active.is_(True))
    if candidate_profile_id is not None:
        stmt = stmt.where(SearchProfile.candidate_profile_id == candidate_profile_id)
    return db.scalar(stmt.order_by(desc(SearchProfile.updated_at)).limit(1))


def _upsert_candidate_record(
    db: Session,
    *,
    raw_cv_text: str,
    cv_format: str = "text",
    raw_cv_source: str | None = None,
    full_name: str | None = None,
    email: str | None = None,
    phone: str | None = None,
    location: str | None = None,
    source_filename: str | None = None,
    work_history_notes: str | None = None,
) -> CandidateProfile:
    existing = get_latest_candidate(db)
    if existing is None:
        profile = CandidateProfile(
            full_name=full_name,
            email=email,
            phone=phone,
            location=location,
            raw_cv_text=raw_cv_text,
            cv_format=cv_format,
            raw_cv_source=raw_cv_source,
            source_filename=source_filename,
            work_history_notes=work_history_notes,
        )
        db.add(profile)
    else:
        cv_changed = existing.raw_cv_text.strip() != raw_cv_text.strip()
        existing.raw_cv_text = raw_cv_text
        existing.cv_format = cv_format
        existing.raw_cv_source = raw_cv_source
        if full_name is not None:
            existing.full_name = full_name
        if email is not None:
            existing.email = email
        if phone is not None:
            existing.phone = phone
        if location is not None:
            existing.location = location
        if source_filename is not None:
            existing.source_filename = source_filename
        if work_history_notes is not None:
            existing.work_history_notes = work_history_notes
        if cv_changed:
            existing.parsed_cv_json = None
        profile = existing

    db.commit()
    db.refresh(profile)
    return profile


@router.get("/candidate", response_model=CandidateProfileRead | None)
def read_candidate_profile(db: Session = Depends(get_db)) -> CandidateProfile | None:
    """Return the active candidate CV profile, or null if not yet set."""
    return get_latest_candidate(db)


@router.post("/candidate", response_model=CandidateProfileRead)
def upsert_candidate_profile(
    payload: CandidateProfileUpsert,
    db: Session = Depends(get_db),
) -> CandidateProfile:
    """Create or update the active candidate CV profile (auto-detecting LaTeX source)."""
    candidate_tex = payload.raw_cv_source or payload.raw_cv_text
    if payload.cv_format == "latex" or is_latex_content(candidate_tex):
        cv_format = "latex"
        raw_source = candidate_tex
        plain_text = extract_latex_text(candidate_tex)
        if len(plain_text) < 10:
            plain_text = payload.raw_cv_text
    else:
        cv_format = payload.cv_format or "text"
        raw_source = payload.raw_cv_source
        plain_text = payload.raw_cv_text

    return _upsert_candidate_record(
        db,
        raw_cv_text=plain_text,
        cv_format=cv_format,
        raw_cv_source=raw_source,
        full_name=payload.full_name,
        email=payload.email,
        phone=payload.phone,
        location=payload.location,
        source_filename=payload.source_filename,
        work_history_notes=payload.work_history_notes,
    )


@router.post("/candidate/upload", response_model=CandidateProfileRead)
async def upload_candidate_cv(
    file: UploadFile = File(...),
    work_history_notes: str | None = Form(default=None),
    db: Session = Depends(get_db),
) -> CandidateProfile:
    """Upload a PDF, DOCX, LaTeX (.tex), MD, or TXT CV file and save extracted text to PostgreSQL."""
    raw_bytes = await file.read()
    try:
        extracted = extract_cv_upload(file.filename or "cv.txt", raw_bytes)
    except CVExtractionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return _upsert_candidate_record(
        db,
        raw_cv_text=extracted.plain_text,
        cv_format=extracted.cv_format,
        raw_cv_source=extracted.raw_source,
        source_filename=file.filename,
        work_history_notes=work_history_notes,
    )


@router.post("/candidate/{profile_id}/parse", response_model=CandidateProfileRead)
def parse_candidate_cv_with_llm(
    profile_id: int,
    db: Session = Depends(get_db),
    provider: GeminiProvider = Depends(get_gemini_provider),
) -> CandidateProfile:
    """Parse candidate CV text into structured JSON using the active AI provider."""
    profile = db.get(CandidateProfile, profile_id)
    if profile is None:
        raise HTTPException(status_code=404, detail="Candidate profile not found.")
    try:
        parsed = provider.parse_cv(profile.raw_cv_text)
    except GeminiConfigError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except GeminiAPIError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    profile.parsed_cv_json = parsed.model_dump()
    if not profile.full_name and parsed.full_name:
        profile.full_name = parsed.full_name[:200]
    if not profile.email and parsed.email:
        profile.email = parsed.email[:255]
    if not profile.phone and parsed.phone:
        profile.phone = parsed.phone[:100]
    if not profile.location and parsed.location:
        profile.location = parsed.location[:200]
    db.commit()
    db.refresh(profile)
    return profile


@router.get("/search", response_model=SearchProfileRead | None)
def read_search_profile(db: Session = Depends(get_db)) -> SearchProfile | None:
    """Return the active desired job search specification, or null if not set."""
    return get_active_search_profile(db)


@router.post("/search", response_model=SearchProfileRead)
def upsert_search_profile(
    payload: SearchProfileUpsert,
    db: Session = Depends(get_db),
) -> SearchProfile:
    """Create or update the active desired job search specification."""
    candidate_id = payload.candidate_profile_id
    if candidate_id is None:
        cand = get_latest_candidate(db)
        if cand is None:
            raise HTTPException(
                status_code=400,
                detail="Please upload or save your CV before saving desired job preferences.",
            )
        candidate_id = cand.id

    existing = get_active_search_profile(db, candidate_profile_id=candidate_id)
    sources_dict = payload.sources_config.model_dump()
    if existing is None:
        sp = SearchProfile(
            candidate_profile_id=candidate_id,
            name=payload.name,
            target_roles=payload.target_roles,
            required_skills=payload.required_skills,
            preferred_skills=payload.preferred_skills,
            locations=payload.locations,
            remote_preference=payload.remote_preference,
            excluded_keywords=payload.excluded_keywords,
            min_salary=payload.min_salary,
            max_jobs_to_evaluate=payload.max_jobs_to_evaluate,
            sources_config=sources_dict,
            is_active=True,
        )
        db.add(sp)
    else:
        existing.name = payload.name
        existing.target_roles = payload.target_roles
        existing.required_skills = payload.required_skills
        existing.preferred_skills = payload.preferred_skills
        existing.locations = payload.locations
        existing.remote_preference = payload.remote_preference
        existing.excluded_keywords = payload.excluded_keywords
        existing.min_salary = payload.min_salary
        existing.max_jobs_to_evaluate = payload.max_jobs_to_evaluate
        existing.sources_config = sources_dict
        sp = existing

    db.commit()
    db.refresh(sp)
    return sp
