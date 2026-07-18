"""Application configuration via pydantic-settings."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = REPO_ROOT / ".env"


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables and root .env."""

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = (
        "postgresql+psycopg://jobsearch:jobsearch_dev@localhost:5432/jobsearch_pipeline"
    )

    # Active LLM provider override (blank = auto-detect local Antigravity/Claude/Codex/Gemini)
    llm_provider: str = ""
    llm_model: str = ""

    # Cloud API keys & endpoints
    gemini_api_key: str = ""
    google_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"
    anthropic_api_key: str = ""
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    ollama_base_url: str = "http://localhost:11434"

    # Optional explicit CLI binary paths for local agent providers
    agy_cli_path: str = ""
    claude_cli_path: str = ""
    codex_cli_path: str = ""
    gemini_cli_path: str = ""

    backend_host: str = "127.0.0.1"
    backend_port: int = 8000

    @property
    def effective_gemini_key(self) -> str:
        return (self.gemini_api_key or self.google_api_key or "").strip()

    @property
    def repo_root(self) -> Path:
        return REPO_ROOT

    @property
    def agents_dir(self) -> Path:
        return REPO_ROOT / ".agents"

    @property
    def frontend_dist_dir(self) -> Path:
        return REPO_ROOT / "frontend" / "dist"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
