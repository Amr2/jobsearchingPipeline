"""Unit tests for URL canonicalization, deduplication hash, and pre-filtering."""

from types import SimpleNamespace

from app.services.ingestion.base import NormalizedJob
from app.services.ingestion.dedup import canonicalize_url, compute_dedupe_hash
from app.services.ingestion.prefilter import prefilter_jobs


def test_canonicalize_url_strips_tracking_params():
    u1 = "https://boards.greenhouse.io/acme/jobs/123/?utm_source=linkedin&gh_src=abc"
    u2 = "https://boards.greenhouse.io/acme/jobs/123"
    assert canonicalize_url(u1) == canonicalize_url(u2)

    j1 = NormalizedJob(source="greenhouse", url=u1, title="Backend Eng", company="Acme", description_text="Python")
    j2 = NormalizedJob(source="greenhouse", url=u2, title="Backend Eng", company="Acme", description_text="Python")
    assert compute_dedupe_hash(j1) == compute_dedupe_hash(j2)


def test_prefilter_excludes_keywords_ranks_relevance_and_keeps_manual_jobs():
    sp = SimpleNamespace(
        target_roles=["Backend Engineer"],
        required_skills=["Python", "PostgreSQL"],
        preferred_skills=["Docker"],
        locations=[],
        remote_preference="remote",
        excluded_keywords=["crypto", "php"],
        max_jobs_to_evaluate=2,
    )
    jobs = [
        SimpleNamespace(
            id=1,
            title="Senior Backend Engineer",
            company="GoodCo",
            location="Remote",
            is_remote=True,
            is_manual=False,
            description_text="Looking for Python, PostgreSQL, and Docker.",
        ),
        SimpleNamespace(
            id=2,
            title="Backend Engineer (Crypto)",
            company="CoinCo",
            location="Remote",
            is_remote=True,
            is_manual=False,
            description_text="Crypto exchange using Python and PostgreSQL.",
        ),
        SimpleNamespace(
            id=3,
            title="Onsite Java Engineer",
            company="BankCo",
            location="New York",
            is_remote=False,
            is_manual=False,
            description_text="Onsite only Java role.",
        ),
        SimpleNamespace(
            id=4,
            title="Staff Engineer",
            company="DreamCo",
            location="London (Onsite)",
            is_remote=False,
            is_manual=True,
            description_text="Specific wanted manual job.",
        ),
    ]
    selected, filtered_out = prefilter_jobs(jobs, sp)
    selected_ids = [m.job.id for m in selected]
    assert 4 in selected_ids  # Manual job bypasses remote/keyword filters
    assert 1 in selected_ids
    assert 2 not in selected_ids  # Excluded keyword 'crypto'
    assert 3 not in selected_ids  # Onsite dropped under remote preference
    assert filtered_out == 2


def test_word_boundary_prevents_false_substring_matches():
    from app.services.ingestion.prefilter import term_in_text

    # Short tech terms must not match inside everyday words or other frameworks
    assert term_in_text("Looking for Go developer", "go") is True
    assert term_in_text("Good communication skills", "go") is False

    assert term_in_text("Experience building AI agents", "ai") is True
    assert term_in_text("Send your email today", "ai") is False

    assert term_in_text("Strong Java and Spring Boot", "java") is True
    assert term_in_text("Modern JavaScript and TypeScript", "java") is False

    assert term_in_text("Built RESTful APIs in Python and C++.", "C++") is True
    assert term_in_text("Managed CI/CD pipelines", "CI/CD") is True


def test_strict_prefilter_rejects_unrelated_roles_and_returns_zero_when_none_match():
    candidate = SimpleNamespace(
        raw_cv_text="Jane Doe - Senior Backend Engineer with Python, FastAPI, PostgreSQL, Docker.",
        parsed_cv_json={
            "target_roles": ["Senior Backend Engineer"],
            "skills": ["Python", "FastAPI", "PostgreSQL", "Docker", "Kubernetes"],
        },
    )
    sp = SimpleNamespace(
        target_roles=["Backend Engineer"],
        required_skills=["Python", "FastAPI"],
        preferred_skills=["PostgreSQL", "Docker"],
        locations=[],
        remote_preference="remote",
        excluded_keywords=[],
        max_jobs_to_evaluate=10,
        sources_config={"match_strictness": "strict"},
    )
    unrelated_jobs = [
        SimpleNamespace(
            id=10,
            title="Civil Engineer",
            company="BuildCo",
            location="Remote",
            is_remote=True,
            is_manual=False,
            description_text="Licensed Civil Engineer for highway bridge structural design and AutoCAD.",
        ),
        SimpleNamespace(
            id=11,
            title="Account Executive",
            company="SalesCo",
            location="Remote",
            is_remote=True,
            is_manual=False,
            description_text="Own SaaS sales quota and outbound pipeline.",
        ),
        SimpleNamespace(
            id=12,
            title="Registered Nurse",
            company="HealthCo",
            location="Remote",
            is_remote=True,
            is_manual=False,
            description_text="Telehealth Registered Nurse triage.",
        ),
    ]

    selected_none, filtered_out = prefilter_jobs(unrelated_jobs, sp, candidate=candidate)
    assert selected_none == []
    assert filtered_out == 3

    matching_job = SimpleNamespace(
        id=13,
        title="Senior Backend Developer",
        company="ApiCo",
        location="Remote",
        is_remote=True,
        is_manual=False,
        description_text="Build backend microservices in Python, FastAPI, PostgreSQL, and Docker.",
    )
    selected_one, filtered_out_2 = prefilter_jobs(
        unrelated_jobs + [matching_job],
        sp,
        candidate=candidate,
    )
    assert [m.job.id for m in selected_one] == [13]
    assert "Python" in selected_one[0].matched_required_skills
    assert filtered_out_2 == 3

