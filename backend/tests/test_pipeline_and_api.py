"""End-to-end API + PostgreSQL integration tests using StubGeminiProvider."""

from io import BytesIO

SAMPLE_CV_TEXT = """
Jane Doe
jane.doe@example.com | +1-555-0100 | linkedin.com/in/janedoe

Summary
Senior Backend Engineer with 7 years of experience building Python and PostgreSQL platforms.

Experience
Senior Backend Engineer - Acme Cloud (2022 - Present)
- Reduced API p95 latency by 42% using PostgreSQL indexing and FastAPI async workers.
- Built containerized services with Docker handling 3x traffic growth.

Skills
Python, FastAPI, PostgreSQL, Docker, SQLAlchemy

Education
B.S. Computer Science
"""

SAMPLE_LINKEDIN_CSV = """Notes:
"When exporting your connection data, you may notice..."

First Name,Last Name,URL,Email Address,Company,Position,Connected On
Alex,Rivera,https://linkedin.com/in/arivera,,DreamCo Inc.,Staff Engineer,15 Nov 2026
Sam,Patel,https://linkedin.com/in/spatel,,Other Corp,PM,02 Nov 2026
"""


def test_full_manual_pipeline_ats_tailoring_tracker_and_network(api_client):
    # 1. Health & Skills endpoints
    health = api_client.get("/api/health")
    assert health.status_code == 200
    data = health.json()
    assert data["database"] == "connected"
    assert data["skills_count"] >= 7

    skills = api_client.get("/api/skills")
    assert skills.status_code == 200
    assert len(skills.json()) >= 7

    # 2. Save Candidate CV & parse with Gemini stub
    cand_resp = api_client.post(
        "/api/profiles/candidate",
        json={
            "raw_cv_text": SAMPLE_CV_TEXT,
            "work_history_notes": "Led 4-person backend migration at Acme Cloud.",
        },
    )
    assert cand_resp.status_code == 200
    cand_id = cand_resp.json()["id"]

    parsed_resp = api_client.post(f"/api/profiles/candidate/{cand_id}/parse")
    assert parsed_resp.status_code == 200
    assert parsed_resp.json()["full_name"] == "Jane Doe"
    assert "Python" in parsed_resp.json()["parsed_cv_json"]["skills"]

    # 3. Save Desired Job SearchProfile (disable external HTTP feeds in offline test)
    sp_resp = api_client.post(
        "/api/profiles/search",
        json={
            "candidate_profile_id": cand_id,
            "name": "Backend Python Search",
            "target_roles": ["Senior Backend Engineer"],
            "required_skills": ["Python", "FastAPI", "PostgreSQL"],
            "preferred_skills": ["Docker", "Kubernetes"],
            "remote_preference": "remote",
            "excluded_keywords": ["crypto"],
            "max_jobs_to_evaluate": 5,
            "sources_config": {
                "linkedin": False,
                "indeed": False,
                "glassdoor": False,
                "zip_recruiter": False,
                "google_jobs": False,
                "bayt": False,
                "remotive": False,
                "arbeitnow": False,
                "remoteok": False,
                "himalayas": False,
                "jobicy": False,
                "weworkremotely": False,
                "themuse": False,
                "greenhouse_boards": [],
                "lever_companies": [],
                "ashby_boards": [],
                "smartrecruiters_companies": [],
                "include_cached_db_jobs": False,
            },
        },
    )
    assert sp_resp.status_code == 200
    sp_id = sp_resp.json()["id"]

    # 4. Import LinkedIn Connections.csv
    csv_resp = api_client.post(
        "/api/network/import-csv",
        files={"file": ("Connections.csv", BytesIO(SAMPLE_LINKEDIN_CSV.encode("utf-8")), "text/csv")},
    )
    assert csv_resp.status_code == 200
    assert csv_resp.json()["imported_count"] == 2

    # 5. Trigger Manual Pipeline Run synchronously with pasted wanted job
    run_resp = api_client.post(
        "/api/pipeline/run?sync=true",
        json={
            "candidate_profile_id": cand_id,
            "search_profile_id": sp_id,
            "manual_jobs": [
                {
                    "title": "Senior Backend Engineer",
                    "company": "DreamCo",
                    "location": "Remote",
                    "is_remote": True,
                    "salary_text": "$170k - $200k",
                    "url": "https://dreamco.example.com/jobs/backend-1",
                    "description_text": (
                        "Seeking a Senior Backend Engineer proficient in Python, FastAPI, "
                        "PostgreSQL, Docker, and Kubernetes to build high-throughput APIs."
                    ),
                }
            ],
        },
    )
    assert run_resp.status_code == 200
    run_data = run_resp.json()
    assert run_data["trigger_type"] == "manual"
    assert run_data["status"] == "completed"
    assert run_data["stats"]["fetched"] == 1
    assert run_data["stats"]["deduped_new"] == 1
    assert run_data["stats"]["evaluated"] == 1
    assert run_data["stats"]["network_matched_jobs"] == 1

    # 6. Verify ranked jobs + ATS rating + warm contact
    jobs_resp = api_client.get("/api/jobs")
    assert jobs_resp.status_code == 200
    jobs = jobs_resp.json()
    assert len(jobs) == 1
    job_id = jobs[0]["id"]
    assert jobs[0]["latest_evaluation"]["overall_score"] == 86.5
    assert jobs[0]["latest_evaluation"]["recommendation"] == "strong_apply"
    assert jobs[0]["warm_contacts_count"] == 1

    # 7. Generate Tailored Resume & Cover Letter with Gemini stub
    tailor_resp = api_client.post(f"/api/jobs/{job_id}/tailor-resume")
    assert tailor_resp.status_code == 200
    assert tailor_resp.json()["artifact_type"] == "tailored_resume"
    assert "Jane Doe" in tailor_resp.json()["content_markdown"]

    cl_resp = api_client.post(f"/api/jobs/{job_id}/cover-letter")
    assert cl_resp.status_code == 200
    assert cl_resp.json()["artifact_type"] == "cover_letter"
    assert cl_resp.json()["content_markdown"].startswith("Dear Hiring Manager,")

    # 8. Update Application Tracker & export CSV
    patch_resp = api_client.patch(
        f"/api/applications/{job_id}",
        json={"status": "applied", "notes": "Reached out to Alex Rivera for referral."},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["status"] == "applied"
    assert patch_resp.json()["applied_at"] is not None

    export_resp = api_client.get("/api/applications/export.csv")
    assert export_resp.status_code == 200
    assert "DreamCo" in export_resp.text
    assert "applied" in export_resp.text

    # 9. Verify network matches endpoint
    net_matches = api_client.get("/api/network/matches")
    assert net_matches.status_code == 200
    assert len(net_matches.json()) == 1
    assert net_matches.json()[0]["contacts"][0]["first_name"] == "Alex"


def test_providers_hub_and_latex_cv_upload_tailor(api_client):
    # 1. Provider hub lists all 8 local & cloud providers with full model catalogs
    prov_resp = api_client.get("/api/providers")
    assert prov_resp.status_code == 200
    overview = prov_resp.json()
    provider_ids = [p["id"] for p in overview["providers"]]
    assert "antigravity_cli" in provider_ids
    assert "claude_cli" in provider_ids
    assert "codex_cli" in provider_ids
    assert "anthropic_api" in provider_ids
    assert "openai_api" in provider_ids
    assert "gemini_api" in provider_ids
    for p in overview["providers"]:
        assert len(p["models"]) >= 4

    # Select Anthropic model cleanly
    sel_resp = api_client.post(
        "/api/providers/select",
        json={
            "provider_id": "anthropic_api",
            "model": "claude-opus-5-5",
            "api_key": "sk-ant-test-key",
        },
    )
    assert sel_resp.status_code == 200
    assert sel_resp.json()["active_provider_id"] == "anthropic_api"
    assert sel_resp.json()["active_model"] == "claude-opus-5-5"

    # 2. Upload LaTeX (.tex) CV
    tex_source = (
        r"\documentclass{article}\begin{document}"
        r"\section{Experience}\resumeItem{Built FastAPI APIs reducing latency by 42\%.}"
        r"\section{Skills}Python, FastAPI, PostgreSQL"
        r"\end{document}"
    )
    up_resp = api_client.post(
        "/api/profiles/candidate/upload",
        files={"file": ("resume.tex", BytesIO(tex_source.encode("utf-8")), "text/plain")},
    )
    assert up_resp.status_code == 200
    cand_data = up_resp.json()
    assert cand_data["cv_format"] == "latex"
    assert r"\documentclass" in cand_data["raw_cv_source"]
    assert "42%" in cand_data["raw_cv_text"]

    # 3. Add manual job & tailor resume in LaTeX format
    manual_resp = api_client.post(
        "/api/jobs/manual",
        json={
            "paste": {
                "title": "Senior Python Engineer",
                "company": "TexCorp",
                "location": "Remote",
                "is_remote": True,
                "description_text": "Seeking Senior Python Engineer with FastAPI and PostgreSQL.",
            },
            "evaluate_immediately": True,
        },
    )
    assert manual_resp.status_code == 200
    job_id = manual_resp.json()["id"]

    tailor_tex = api_client.post(
        f"/api/jobs/{job_id}/tailor-resume",
        json={"output_format": "auto"},
    )
    assert tailor_tex.status_code == 200
    art = tailor_tex.json()
    assert art["metadata_json"]["output_format"] == "latex"
    assert r"\documentclass" in art["content_markdown"]


def test_zero_match_archives_jobs_for_other_pipelines(api_client, monkeypatch):
    from app.services.ingestion.base import NormalizedJob
    import app.services.pipeline as pipeline_svc

    # 1. Create candidate & strict backend search profile
    cand = api_client.post(
        "/api/profiles/candidate",
        json={"raw_cv_text": SAMPLE_CV_TEXT},
    ).json()
    api_client.post(f"/api/profiles/candidate/{cand['id']}/parse")

    sp = api_client.post(
        "/api/profiles/search",
        json={
            "candidate_profile_id": cand["id"],
            "name": "Strict Backend Search",
            "target_roles": ["Senior Backend Engineer"],
            "required_skills": ["Python", "FastAPI", "PostgreSQL"],
            "remote_preference": "remote",
            "sources_config": {
                "linkedin": False,
                "indeed": False,
                "glassdoor": False,
                "zip_recruiter": False,
                "google_jobs": False,
                "bayt": False,
                "remotive": True,
                "arbeitnow": False,
                "remoteok": False,
                "himalayas": False,
                "jobicy": False,
                "weworkremotely": False,
                "themuse": False,
                "greenhouse_boards": [],
                "lever_companies": [],
                "ashby_boards": [],
                "smartrecruiters_companies": [],
                "match_strictness": "strict",
                "include_cached_db_jobs": True,
            },
        },
    ).json()

    # Mock Remotive to return unrelated jobs only
    monkeypatch.setattr(
        pipeline_svc,
        "fetch_remotive_jobs",
        lambda **kwargs: [
            NormalizedJob(
                source="remotive",
                external_id="unrel-1",
                url="https://example.com/jobs/nurse-1",
                title="Registered Nurse",
                company="ClinicCo",
                location="Remote",
                is_remote=True,
                description_text="Patient bedside care and hospital triage.",
            ),
            NormalizedJob(
                source="remotive",
                external_id="unrel-2",
                url="https://example.com/jobs/sales-2",
                title="Enterprise Account Executive",
                company="SalesForceful",
                location="Remote",
                is_remote=True,
                description_text="B2B SaaS cold outbound enterprise sales quota.",
            ),
        ],
    )

    run = api_client.post(
        "/api/pipeline/run?sync=true",
        json={"candidate_profile_id": cand["id"], "search_profile_id": sp["id"]},
    )
    assert run.status_code == 200
    stats = run.json()["stats"]
    assert stats["fetched"] == 2
    assert stats["matched"] == 0
    assert stats["evaluated"] == 0
    assert stats["prefiltered_out"] == 2

    # Matched scope returns empty list (honest 0 match), while archive keeps both jobs
    matched_jobs = api_client.get("/api/jobs?scope=matched")
    assert matched_jobs.status_code == 200
    assert matched_jobs.json() == []

    archived_jobs = api_client.get("/api/jobs?scope=all_cached")
    assert archived_jobs.status_code == 200
    assert len(archived_jobs.json()) == 2

    counts = api_client.get("/api/jobs/counts").json()
    assert counts["matched_count"] == 0
    assert counts["archived_total"] == 2


def test_concurrent_pipeline_and_sse_stream(api_client):
    cand = api_client.post(
        "/api/profiles/candidate",
        json={"raw_cv_text": SAMPLE_CV_TEXT},
    ).json()
    api_client.post(f"/api/profiles/candidate/{cand['id']}/parse")

    sp = api_client.post(
        "/api/profiles/search",
        json={
            "candidate_profile_id": cand["id"],
            "name": "Concurrent Search",
            "target_roles": ["Backend Engineer"],
            "required_skills": ["Python", "FastAPI"],
            "remote_preference": "remote",
            "sources_config": {
                "linkedin": False,
                "indeed": False,
                "glassdoor": False,
                "zip_recruiter": False,
                "google_jobs": False,
                "bayt": False,
                "remotive": False,
                "arbeitnow": False,
                "remoteok": False,
                "himalayas": False,
                "jobicy": False,
                "weworkremotely": False,
                "themuse": False,
                "greenhouse_boards": [],
                "lever_companies": [],
                "ashby_boards": [],
                "smartrecruiters_companies": [],
                "concurrency": 3,
                "include_cached_db_jobs": False,
            },
        },
    ).json()

    run = api_client.post(
        "/api/pipeline/run?sync=true",
        json={
            "candidate_profile_id": cand["id"],
            "search_profile_id": sp["id"],
            "concurrency": 3,
            "manual_jobs": [
                {
                    "title": f"Backend Python Engineer #{idx}",
                    "company": f"ScaleCo {idx}",
                    "location": "Remote",
                    "is_remote": True,
                    "url": f"https://scaleco.example.com/jobs/{idx}",
                    "description_text": "Python, FastAPI, PostgreSQL microservice architecture.",
                }
                for idx in range(1, 4)
            ],
        },
    )
    assert run.status_code == 200
    run_data = run.json()
    assert run_data["status"] == "completed"
    assert run_data["stats"]["evaluated"] == 3
    assert len(run_data["stats"]["recent_evaluated"]) == 3

    matched = api_client.get("/api/jobs?scope=matched").json()
    assert len(matched) == 3

    # Verify SSE endpoint streams completed run JSON payload cleanly
    sse = api_client.get(f"/api/pipeline/runs/{run_data['id']}/stream")
    assert sse.status_code == 200
    assert "text/event-stream" in sse.headers["content-type"]
    assert '"status": "completed"' in sse.text or '"status":"completed"' in sse.text


