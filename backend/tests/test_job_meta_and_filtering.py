"""Tests for normalized job metadata extraction, enriched API responses, sorting, and filtering."""

from datetime import datetime, timezone

from app.models import (
    ATSEvaluation,
    Application,
    CandidateProfile,
    Job,
    NetworkContact,
    TailoredArtifact,
)
from app.services.job_meta import extract_job_meta, parse_salary_floor


def test_extract_job_meta_and_parse_salary_floor():
    assert parse_salary_floor("$150k - $180k") == 150000.0
    assert parse_salary_floor("USD150,000 - USD190,000 (yearly)") == 150000.0
    assert parse_salary_floor("$80/hr") == 166400.0
    assert parse_salary_floor("$6,000/mo") == 72000.0
    assert parse_salary_floor(None) is None
    assert parse_salary_floor("Competitive") is None

    # Defensive non-dict payloads must never crash
    empty_meta = extract_job_meta("not-a-dict", "Python FastAPI engineer", None)
    assert empty_meta["job_type"] is None
    assert empty_meta["tags"] == []
    assert empty_meta["description_word_count"] == 3

    rich_meta = extract_job_meta(
        {
            "job_type": "full_time",
            "levels": [{"name": "Senior Level"}],
            "department": {"label": "Platform Engineering"},
            "industry": "Developer Tools",
            "tags": ["Python", "FastAPI", "PostgreSQL"],
        },
        "Senior backend API role with Kubernetes and Python.",
        "$160k - $200k",
    )
    assert rich_meta["job_type"] == "Full Time"
    assert rich_meta["job_level"] == "Senior Level"
    assert rich_meta["department"] == "Platform Engineering"
    assert rich_meta["company_industry"] == "Developer Tools"
    assert rich_meta["tags"] == ["Python", "FastAPI", "PostgreSQL"]
    assert rich_meta["description_word_count"] == 8
    assert rich_meta["salary_estimate_annual"] == 160000.0


def test_jobs_and_applications_enriched_meta_sorting_and_filters(api_client, pg_session):
    cand = CandidateProfile(
        full_name="Jane Doe",
        raw_cv_text="Senior Backend Engineer Python FastAPI PostgreSQL",
        cv_format="markdown",
    )
    pg_session.add(cand)
    pg_session.flush()

    j1 = Job(
        source="linkedin",
        external_id="li-1",
        url="https://linkedin.com/jobs/view/1",
        canonical_url="https://linkedin.com/jobs/view/1",
        dedupe_hash="hash-1",
        title="Backend Python Engineer",
        company="ZebraCo",
        company_normalized="zebraco",
        location="Remote, US",
        is_remote=True,
        salary_text="$180,000 - $210,000",
        description_text="Build high throughput Python FastAPI services.",
        raw_payload={"job_type": "full_time", "seniority": "Senior", "tags": ["Python", "FastAPI"]},
        posted_at=datetime(2026, 11, 20, tzinfo=timezone.utc),
    )
    j2 = Job(
        source="remotive",
        external_id="rem-2",
        url="https://remotive.com/remote-jobs/2",
        canonical_url="https://remotive.com/remote-jobs/2",
        dedupe_hash="hash-2",
        title="Platform Engineer",
        company="AlphaCo",
        company_normalized="alphaco",
        location="Berlin",
        is_remote=False,
        salary_text="$130k - $150k",
        description_text="Manage Kubernetes and PostgreSQL clusters.",
        raw_payload={"job_type": "contract", "category": "DevOps", "tags": ["Kubernetes"]},
        posted_at=datetime(2026, 11, 25, tzinfo=timezone.utc),
    )
    j3 = Job(
        source="greenhouse",
        external_id="gh-3",
        url="https://boards.greenhouse.io/beta/jobs/3",
        canonical_url="https://boards.greenhouse.io/beta/jobs/3",
        dedupe_hash="hash-3",
        title="Staff Backend Engineer",
        company="MiddleCo",
        company_normalized="middleco",
        location="Remote",
        is_remote=True,
        salary_text=None,
        description_text="Architecture role without listed salary.",
        raw_payload={"department": "Infrastructure", "levels": [{"name": "Staff"}]},
        is_manual=True,
    )
    pg_session.add_all([j1, j2, j3])
    pg_session.flush()

    ev1 = ATSEvaluation(
        candidate_profile_id=cand.id,
        job_id=j1.id,
        overall_score=91.0,
        ats_keyword_score=88.0,
        skills_match_score=92.0,
        experience_match_score=90.0,
        ats_readability_score=95.0,
        recommendation="strong_apply",
        matched_keywords=["Python", "FastAPI"],
        missing_keywords=["Go"],
        rationale="Excellent fit",
        warm_contacts_count=1,
        model_used="antigravity_cli:gemini-4",
    )
    ev2 = ATSEvaluation(
        candidate_profile_id=cand.id,
        job_id=j2.id,
        overall_score=74.0,
        ats_keyword_score=70.0,
        skills_match_score=76.0,
        experience_match_score=72.0,
        ats_readability_score=80.0,
        recommendation="apply",
        matched_keywords=["PostgreSQL"],
        missing_keywords=["Terraform"],
        rationale="Good fit",
        warm_contacts_count=0,
        model_used="gemini_api:gemini-2.5-pro",
    )
    ev3 = ATSEvaluation(
        candidate_profile_id=cand.id,
        job_id=j3.id,
        overall_score=82.0,
        ats_keyword_score=80.0,
        skills_match_score=84.0,
        experience_match_score=82.0,
        ats_readability_score=85.0,
        recommendation="strong_apply",
        matched_keywords=["Python"],
        missing_keywords=[],
        rationale="Manual dream role",
        warm_contacts_count=0,
        model_used="antigravity_cli:gemini-4",
    )
    pg_session.add_all([ev1, ev2, ev3])

    pg_session.add(
        NetworkContact(
            candidate_profile_id=cand.id,
            first_name="Alex",
            last_name="Lee",
            company="ZebraCo",
            company_normalized="zebraco",
        )
    )
    pg_session.add(
        TailoredArtifact(
            candidate_profile_id=cand.id,
            job_id=j1.id,
            artifact_type="tailored_resume",
            content_markdown="# Tailored Resume",
            model_used="stub",
        )
    )
    pg_session.add(
        Application(
            candidate_profile_id=cand.id,
            job_id=j1.id,
            status="applied",
            notes="Referred by Alex",
            applied_at=datetime(2026, 11, 26, tzinfo=timezone.utc),
            follow_up_at=datetime(2026, 12, 3, tzinfo=timezone.utc),
        )
    )
    pg_session.add(
        Application(
            candidate_profile_id=cand.id,
            job_id=j2.id,
            status="shortlisted",
            notes="Check German visa",
        )
    )
    pg_session.commit()

    # 1. Enriched GET /api/jobs + null-safe asc/desc salary sorting
    sal_desc = api_client.get("/api/jobs?sort_by=salary&sort_dir=desc").json()
    assert [row["company"] for row in sal_desc] == ["ZebraCo", "AlphaCo", "MiddleCo"]
    assert sal_desc[0]["meta"]["job_type"] == "Full Time"
    assert sal_desc[0]["meta"]["job_level"] == "Senior"
    assert sal_desc[0]["has_tailored_resume"] is True
    assert sal_desc[0]["has_cover_letter"] is False
    assert sal_desc[0]["application_notes"] == "Referred by Alex"

    # Even in ascending sort, NULL salary (MiddleCo) stays last
    sal_asc = api_client.get("/api/jobs?sort_by=salary&sort_dir=asc").json()
    assert [row["company"] for row in sal_asc] == ["AlphaCo", "ZebraCo", "MiddleCo"]

    # Company alphabetical ascending sort
    comp_asc = api_client.get("/api/jobs?sort_by=company&sort_dir=asc").json()
    assert [row["company"] for row in comp_asc] == ["AlphaCo", "MiddleCo", "ZebraCo"]

    # Backend filter params
    remote_sal = api_client.get("/api/jobs?is_remote=true&has_salary=true").json()
    assert [row["company"] for row in remote_sal] == ["ZebraCo"]

    warm_only = api_client.get("/api/jobs?has_warm_contacts=true").json()
    assert [row["company"] for row in warm_only] == ["ZebraCo"]

    # 2. Enriched GET /api/applications + PATCH clearing follow_up_at
    apps = api_client.get("/api/applications").json()
    assert len(apps) == 2
    by_company = {a["company"]: a for a in apps}
    z_app = by_company["ZebraCo"]
    assert z_app["source"] == "linkedin"
    assert z_app["is_remote"] is True
    assert z_app["salary_text"] == "$180,000 - $210,000"
    assert z_app["warm_contacts_count"] == 1
    assert z_app["artifacts_count"] == 1
    assert z_app["has_tailored_resume"] is True
    assert z_app["latest_evaluation"]["overall_score"] == 91.0
    assert z_app["meta"]["job_type"] == "Full Time"

    # Verify follow_up_at can be explicitly cleared via PATCH
    cleared = api_client.patch(
        f"/api/applications/{j1.id}",
        json={"status": "interviewing", "follow_up_at": None},
    )
    assert cleared.status_code == 200
    assert cleared.json()["follow_up_at"] is None
    assert cleared.json()["status"] == "interviewing"
