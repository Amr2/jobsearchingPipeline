"""Health check endpoint reporting PostgreSQL, active AI provider, and ported skills status."""

from fastapi import APIRouter, Depends

from app.db import check_db_connection
from app.schemas import HealthResponse
from app.services.gemini_provider import GeminiProvider, get_gemini_provider
from app.services.skill_loader import SkillLoader

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health_check(
    provider: GeminiProvider = Depends(get_gemini_provider),
) -> HealthResponse:
    """Verify PostgreSQL connectivity, active LLM provider status, and loaded skills."""
    db_ok, db_err = check_db_connection()
    skills_count = len(SkillLoader().list_ported_skills())
    detected_count = 0
    if hasattr(provider, "get_overview"):
        detected_count = provider.get_overview().detected_count
    active_id = getattr(provider, "active_provider_id", "gemini_api")
    active_name = getattr(provider, "active_provider_name", "Google Gemini API")
    return HealthResponse(
        status="ok" if db_ok else "degraded",
        database="connected" if db_ok else "error",
        database_error=db_err,
        gemini_configured=provider.is_configured,
        gemini_model=provider.model,
        active_provider=active_id,
        active_provider_name=active_name,
        active_model=provider.model,
        provider_ready=provider.is_configured,
        detected_providers_count=detected_count,
        skills_count=skills_count,
    )
