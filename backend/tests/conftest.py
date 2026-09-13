"""Pytest fixtures: real PostgreSQL test database + deterministic Gemini provider stub."""

from __future__ import annotations

from collections.abc import Generator
import os

from fastapi.testclient import TestClient
import psycopg
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings
from app.db import Base, get_db
from app.main import app
from app.schemas import (
    ATSEvaluationResult,
    CoverLetterResult,
    ParsedCV,
    ParsedCVRole,
    TailoredResumeResult,
)
from app.services.gemini_provider import get_gemini_provider
from app.services.providers.manager import ProviderManager, get_llm_provider


class StubGeminiProvider:
    """Deterministic stub implementing LLMProviderProtocol for API & pipeline tests."""

    def __init__(self, configured: bool = True, model: str = "gemini-3.8-flash"):
        self._configured = configured
        self._model = model

    @property
    def active_provider_id(self) -> str:
        return "gemini_api"

    @property
    def active_provider_name(self) -> str:
        return "Google Gemini API"

    @property
    def model(self) -> str:
        return self._model

    @property
    def is_configured(self) -> bool:
        return self._configured

    @property
    def key_source(self) -> str:
        return "stub" if self._configured else "unconfigured"

    def masked_key(self) -> str | None:
        return "AIza...stub" if self._configured else None

    def configure(self, api_key: str | None, model: str | None = None) -> None:
        if api_key:
            self._configured = True
        if model:
            self._model = model

    def test_connection(self) -> tuple[bool, float, str]:
        return True, 12.5, f"Stubbed connection OK ({self._model})"

    def parse_cv(self, raw_cv_text: str) -> ParsedCV:
        return ParsedCV(
            full_name="Jane Doe",
            email="jane.doe@example.com",
            phone="+1-555-0100",
            location="Remote",
            headline="Senior Backend Engineer",
            years_of_experience_estimate=7.0,
            skills=["Python", "FastAPI", "PostgreSQL", "Docker"],
            roles=[
                ParsedCVRole(
                    title="Senior Backend Engineer",
                    company="Acme Cloud",
                    dates="2022 - Present",
                    highlights=["Reduced API p95 latency by 42% using PostgreSQL indexing."],
                )
            ],
            education=["B.S. Computer Science"],
        )

    def evaluate_cv_ats(
        self,
        *,
        raw_cv_text: str,
        parsed_cv: dict | None,
        deterministic_checks: dict,
        job_title: str,
        company: str,
        location: str | None,
        is_remote: bool,
        salary_text: str | None,
        description_text: str,
        search_preferences: dict,
    ) -> ATSEvaluationResult:
        matched = deterministic_checks.get("deterministic_matched_terms") or ["python", "postgresql"]
        missing = deterministic_checks.get("deterministic_missing_terms") or ["kubernetes"]
        return ATSEvaluationResult(
            overall_score=86.5,
            ats_keyword_score=84.0,
            skills_match_score=88.0,
            experience_match_score=85.0,
            ats_readability_score=90.0,
            recommendation="strong_apply",
            matched_keywords=matched[:8],
            missing_keywords=missing[:5],
            strengths=[f"Strong Python and PostgreSQL alignment for {job_title} at {company}."],
            gaps=["Kubernetes deployment depth not explicitly highlighted."],
            formatting_issues=deterministic_checks.get("warnings") or [],
            suggestions=["Surface FastAPI and Docker production metrics in top 2 bullets."],
            rationale=f"High ATS match for {job_title} at {company} with strong backend alignment.",
        )

    def tailor_resume(
        self,
        *,
        raw_cv_text: str,
        work_history_notes: str | None,
        job_title: str,
        company: str,
        description_text: str,
        ats_evaluation: dict | None,
        output_format: str = "markdown",
        raw_cv_source: str | None = None,
    ) -> TailoredResumeResult:
        if output_format == "latex":
            content = (
                "\\documentclass[11pt]{article}\n\\begin{document}\n"
                f"\\section*{{Jane Doe}}\nBackend Engineer targeting {job_title} at {company}.\n"
                "\\end{document}\n"
            )
        else:
            content = (
                f"# Jane Doe\n\n## Summary\nBackend Engineer targeting {job_title} at {company}.\n\n"
                "## Experience\n- Reduced API p95 latency by 42% using PostgreSQL and FastAPI.\n"
            )
        return TailoredResumeResult(
            tailored_resume_markdown=content,
            change_summary=f"Prioritized Python, FastAPI, and PostgreSQL bullets for {company} ({output_format}).",
            unverified_or_missing_keywords=["kubernetes"],
        )

    def generate_cover_letter(
        self,
        *,
        raw_cv_text: str,
        work_history_notes: str | None,
        tailored_resume_markdown: str | None,
        job_title: str,
        company: str,
        description_text: str,
        ats_evaluation: dict | None,
    ) -> CoverLetterResult:
        return CoverLetterResult(
            cover_letter_markdown=(
                f"Dear Hiring Manager,\n\n"
                f"My background scaling FastAPI and PostgreSQL services aligns directly with {company}'s {job_title} role. "
                f"At Acme Cloud, I cut API p95 latency by 42% through query optimization.\n\n"
                f"Regards, Jane Doe"
            ),
            highlighted_achievements=["Cut API p95 latency by 42% at Acme Cloud"],
        )


def _ensure_test_database(base_url: str) -> str:
    """Create isolated test DB on PostgreSQL instance so user's dev DB stays clean."""
    test_db_name = os.getenv("TEST_POSTGRES_DB", "jobsearch_pipeline_test")
    # Build admin URL (connect to 'postgres' DB) and test URL
    prefix, _db = base_url.rsplit("/", 1)
    admin_url = f"{prefix}/postgres".replace("postgresql+psycopg://", "postgresql://")
    test_sa_url = f"{prefix}/{test_db_name}"

    with psycopg.connect(admin_url, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (test_db_name,))
            if cur.fetchone() is None:
                cur.execute(f'CREATE DATABASE "{test_db_name}"')
    return test_sa_url


@pytest.fixture(scope="session")
def pg_test_engine():
    settings = get_settings()
    test_url = _ensure_test_database(settings.database_url)
    engine = create_engine(test_url, pool_pre_ping=True, future=True)
    import app.models  # noqa: F401

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture()
def pg_session(pg_test_engine) -> Generator[Session, None, None]:
    TestingSessionLocal = sessionmaker(
        bind=pg_test_engine, autoflush=False, autocommit=False, expire_on_commit=False
    )
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        with pg_test_engine.begin() as conn:
            conn.execute(
                text(
                    "TRUNCATE TABLE pipeline_run_matches, tailored_artifacts, ats_evaluations, "
                    "applications, network_contacts, jobs, pipeline_runs, search_profiles, "
                    "candidate_profiles RESTART IDENTITY CASCADE"
                )
            )


@pytest.fixture()
def stub_gemini() -> StubGeminiProvider:
    return StubGeminiProvider()


@pytest.fixture()
def api_client(pg_test_engine, pg_session: Session, stub_gemini: StubGeminiProvider) -> Generator[TestClient, None, None]:
    TestingSessionLocal = sessionmaker(
        bind=pg_test_engine, autoflush=False, autocommit=False, expire_on_commit=False
    )

    def _override_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    provider_mgr = ProviderManager(auto_detect=False)
    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_gemini_provider] = lambda: stub_gemini
    app.dependency_overrides[get_llm_provider] = lambda: provider_mgr

    with TestClient(app) as client:
        yield client

    app.dependency_overrides.clear()
