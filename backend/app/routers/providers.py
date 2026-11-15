"""Multi-provider discovery, model catalog refresh, connection test, and selection endpoints."""

from fastapi import APIRouter, Depends, HTTPException

from app.schemas import (
    ProviderInfo,
    ProviderSelectRequest,
    ProvidersOverview,
    ProviderTestRequest,
    ProviderTestResponse,
)
from app.services.providers.adapters import ProviderConfigError, ProviderExecutionError
from app.services.providers.manager import ProviderManager, get_llm_provider

router = APIRouter(prefix="/api/providers", tags=["providers"])


@router.get("", response_model=ProvidersOverview)
def list_providers(
    manager: ProviderManager = Depends(get_llm_provider),
) -> ProvidersOverview:
    """Return all supported local & cloud AI providers, detection state, and full model catalogs."""
    return manager.get_overview()


@router.post("/detect", response_model=ProvidersOverview)
def rescan_local_providers(
    manager: ProviderManager = Depends(get_llm_provider),
) -> ProvidersOverview:
    """Re-scan the local machine for Antigravity, Claude, Codex, Gemini CLIs, and Ollama."""
    manager.detect_local_providers(fetch_cloud_models=True)
    return manager.get_overview()


@router.post("/select", response_model=ProvidersOverview)
def select_active_provider(
    payload: ProviderSelectRequest,
    manager: ProviderManager = Depends(get_llm_provider),
) -> ProvidersOverview:
    """Connect/switch to a local or cloud AI provider and model."""
    try:
        return manager.select_provider(
            provider_id=payload.provider_id,
            model=payload.model,
            api_key=payload.api_key,
            base_url=payload.base_url,
            cli_path=payload.cli_path,
        )
    except ProviderConfigError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{provider_id}/models/refresh", response_model=ProviderInfo)
def refresh_provider_models(
    provider_id: str,
    manager: ProviderManager = Depends(get_llm_provider),
) -> ProviderInfo:
    """Fetch live available models from the selected provider and merge with catalog."""
    try:
        return manager.refresh_models(provider_id)
    except ProviderConfigError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/test", response_model=ProviderTestResponse)
def test_provider_connection(
    payload: ProviderTestRequest | None = None,
    manager: ProviderManager = Depends(get_llm_provider),
) -> ProviderTestResponse:
    """Verify the selected (or active) provider and model with a lightweight prompt."""
    pid = payload.provider_id if payload and payload.provider_id else manager.active_provider_id
    mdl = payload.model if payload and payload.model else manager.model
    try:
        ok, latency_ms, message = manager.test_connection(provider_id=pid, model=mdl)
        return ProviderTestResponse(
            ok=ok,
            provider_id=pid,
            model=mdl,
            latency_ms=latency_ms,
            message=message,
        )
    except (ProviderConfigError, ProviderExecutionError) as exc:
        return ProviderTestResponse(
            ok=False,
            provider_id=pid,
            model=mdl,
            latency_ms=None,
            message=str(exc),
        )
