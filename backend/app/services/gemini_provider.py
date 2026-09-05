"""Compatibility shim re-exporting unified ProviderManager as get_gemini_provider."""

from app.services.providers.adapters import ProviderConfigError, ProviderExecutionError
from app.services.providers.manager import (
    LLMProviderProtocol,
    ProviderManager,
    get_llm_provider,
)

GeminiConfigError = ProviderConfigError
GeminiAPIError = ProviderExecutionError
GeminiProvider = ProviderManager


def get_gemini_provider() -> ProviderManager:
    """Return the active ProviderManager singleton (supports all local & cloud providers)."""
    return get_llm_provider()
