"""Legacy Gemini settings compatibility endpoints delegating to ProviderManager."""

from fastapi import APIRouter, Depends

from app.schemas import GeminiSettingsRead, GeminiSettingsUpdate, GeminiTestResponse
from app.services.gemini_provider import (
    GeminiAPIError,
    GeminiConfigError,
    GeminiProvider,
    get_gemini_provider,
)

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("/gemini", response_model=GeminiSettingsRead)
def get_gemini_settings(
    provider: GeminiProvider = Depends(get_gemini_provider),
) -> GeminiSettingsRead:
    """Return masked Gemini API configuration status without leaking the full key."""
    masked = provider.masked_key("gemini_api") if hasattr(provider, "get_overview") else provider.masked_key()
    return GeminiSettingsRead(
        configured=bool(masked) or provider.is_configured,
        masked_key=masked,
        model=provider.model,
        source=provider.key_source,
    )


@router.post("/gemini", response_model=GeminiSettingsRead)
def update_gemini_settings(
    payload: GeminiSettingsUpdate,
    provider: GeminiProvider = Depends(get_gemini_provider),
) -> GeminiSettingsRead:
    """Configure or update Gemini API key and model for the active server session."""
    provider.configure(api_key=payload.api_key, model=payload.model)
    masked = provider.masked_key("gemini_api") if hasattr(provider, "get_overview") else provider.masked_key()
    return GeminiSettingsRead(
        configured=provider.is_configured,
        masked_key=masked,
        model=provider.model,
        source=provider.key_source,
    )


@router.post("/gemini/test", response_model=GeminiTestResponse)
def test_gemini_connection(
    provider: GeminiProvider = Depends(get_gemini_provider),
) -> GeminiTestResponse:
    """Run a quick test prompt against the active provider."""
    try:
        ok, latency_ms, msg = provider.test_connection()
        return GeminiTestResponse(ok=ok, model=provider.model, latency_ms=latency_ms, message=msg)
    except (GeminiConfigError, GeminiAPIError) as exc:
        return GeminiTestResponse(ok=False, model=provider.model, latency_ms=None, message=str(exc))
