"""Unit tests for deterministic ATS pre-check."""

from app.services.ats_precheck import run_ats_precheck


SAMPLE_CV = """
Jane Doe
jane@example.com | +1-555-0199 | linkedin.com/in/janedoe

Summary
Senior Backend Engineer with 7 years building scalable Python and PostgreSQL systems.

Experience
- Reduced API latency by 42% using PostgreSQL partial indexes and connection pooling.
- Built FastAPI microservices processing 3x daily event throughput in Docker containers.
- Automated CI checks saving 15+ engineering hours per week.

Skills
Python, FastAPI, PostgreSQL, Docker, SQLAlchemy, Redis

Education
B.S. Computer Science
"""

SAMPLE_JD = """
We are seeking a Senior Backend Engineer with strong Python, FastAPI, PostgreSQL, Docker,
and Kubernetes experience to design resilient distributed APIs.
"""


def test_ats_precheck_detects_sections_metrics_and_keywords():
    res = run_ats_precheck(SAMPLE_CV, SAMPLE_JD, required_skills=["Python", "FastAPI", "Kubernetes"])
    assert res["has_email"] is True
    assert res["has_phone_or_link"] is True
    assert "experience" in res["detected_sections"]
    assert "skills" in res["detected_sections"]
    assert "education" in res["detected_sections"]
    assert res["quantified_metrics_count"] >= 3
    assert "python" in res["deterministic_matched_terms"]
    assert "fastapi" in res["deterministic_matched_terms"]
    assert "kubernetes" in res["deterministic_missing_terms"]
    assert res["keyword_overlap_ratio"] > 0.0


def test_ats_precheck_flags_missing_contact_and_short_cv():
    res = run_ats_precheck("Short text without contact details", SAMPLE_JD)
    assert res["has_email"] is False
    assert any("No email address" in w for w in res["warnings"])
    assert any("appears short" in w for w in res["warnings"])
