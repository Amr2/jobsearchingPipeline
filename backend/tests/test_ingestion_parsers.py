"""Unit tests for public ATS/job board JSON connectors using respx HTTP mocks."""

import httpx
import respx

from app.services.ingestion.arbeitnow import ARBEITNOW_API_URL, fetch_arbeitnow_jobs
from app.services.ingestion.ashby import ASHBY_BOARD_URL, fetch_ashby_jobs
from app.services.ingestion.greenhouse import GREENHOUSE_BOARD_URL, fetch_greenhouse_jobs
from app.services.ingestion.lever import LEVER_POSTINGS_URL, fetch_lever_jobs
from app.services.ingestion.manual import ingest_from_url
from app.services.ingestion.remotive import REMOTIVE_API_URL, fetch_remotive_jobs


@respx.mock
def test_remotive_and_arbeitnow_parsers():
    respx.get(REMOTIVE_API_URL).mock(
        return_value=httpx.Response(
            200,
            json={
                "jobs": [
                    {
                        "id": 101,
                        "url": "https://remotive.com/remote-jobs/python-dev-101",
                        "title": "Python Backend Developer",
                        "company_name": "RemoteCloud",
                        "candidate_required_location": "Worldwide",
                        "salary": "$140k",
                        "publication_date": "2026-11-20T10:00:00",
                        "description": "<p>Build FastAPI and PostgreSQL services.</p>",
                    }
                ]
            },
        )
    )
    rem = fetch_remotive_jobs(search_terms=["Python"])
    assert len(rem) == 1
    assert rem[0].source == "remotive"
    assert rem[0].is_remote is True
    assert "FastAPI" in rem[0].description_text

    respx.get(ARBEITNOW_API_URL).mock(
        return_value=httpx.Response(
            200,
            json={
                "data": [
                    {
                        "slug": "data-eng-22",
                        "company_name": "EuroTech",
                        "title": "Data Platform Engineer",
                        "description": "<p>Python and Postgres pipelines.</p>",
                        "remote": True,
                        "url": "https://www.arbeitnow.com/jobs/data-eng-22",
                        "location": "Berlin, Remote",
                        "created_at": 1732000000,
                    }
                ]
            },
        )
    )
    arb = fetch_arbeitnow_jobs()
    assert len(arb) == 1
    assert arb[0].source == "arbeitnow"
    assert arb[0].company == "EuroTech"


@respx.mock
def test_greenhouse_lever_ashby_and_manual_html():
    respx.get(GREENHOUSE_BOARD_URL.format(board="stripe")).mock(
        return_value=httpx.Response(
            200,
            json={
                "jobs": [
                    {
                        "id": 999,
                        "title": "Staff Infrastructure Engineer",
                        "absolute_url": "https://boards.greenhouse.io/stripe/jobs/999",
                        "location": {"name": "Remote - US"},
                        "updated_at": "2026-11-21T12:00:00Z",
                        "content": "&lt;p&gt;Scale distributed PostgreSQL systems.&lt;/p&gt;",
                    }
                ]
            },
        )
    )
    gh = fetch_greenhouse_jobs("stripe")
    assert len(gh) == 1
    assert gh[0].is_remote is True
    assert "PostgreSQL" in gh[0].description_text

    respx.get(LEVER_POSTINGS_URL.format(company="netflix")).mock(
        return_value=httpx.Response(
            200,
            json=[
                {
                    "id": "abc-123",
                    "text": "Senior Platform Engineer",
                    "hostedUrl": "https://jobs.lever.co/netflix/abc-123",
                    "categories": {"location": "Los Gatos, CA"},
                    "workplaceType": "hybrid",
                    "createdAt": 1732000000000,
                    "descriptionPlain": "Design scalable Python and Go tooling.",
                }
            ],
        )
    )
    lv = fetch_lever_jobs("netflix")
    assert len(lv) == 1
    assert lv[0].source == "lever"

    respx.get(ASHBY_BOARD_URL.format(board="linear")).mock(
        return_value=httpx.Response(
            200,
            json={
                "organizationName": "Linear",
                "jobs": [
                    {
                        "id": "ash-1",
                        "title": "Product Engineer",
                        "location": "Remote",
                        "isRemote": True,
                        "jobUrl": "https://jobs.ashbyhq.com/linear/ash-1",
                        "publishedAt": "2026-11-22T09:00:00Z",
                        "descriptionPlain": "Build fast collaborative software.",
                    }
                ],
            },
        )
    )
    ab = fetch_ashby_jobs("linear")
    assert len(ab) == 1
    assert ab[0].company == "Linear"

    respx.get("https://careers.example.com/jobs/backend").mock(
        return_value=httpx.Response(
            200,
            text="""
            <html><head>
            <title>Backend Engineer - ExampleCorp</title>
            <meta property="og:site_name" content="ExampleCorp"/>
            </head><body><main>
            <h1>Backend Engineer</h1>
            <p>Work with Python, FastAPI, PostgreSQL, and Docker to scale APIs globally.</p>
            </main></body></html>
            """,
        )
    )
    manual_job = ingest_from_url("https://careers.example.com/jobs/backend")
    assert manual_job.is_manual is True
    assert manual_job.company == "ExampleCorp"
    assert "FastAPI" in manual_job.description_text



@respx.mock
def test_remotive_empty_result_has_no_unfiltered_fallback():
    route = respx.get(REMOTIVE_API_URL).mock(
        return_value=httpx.Response(200, json={"jobs": []})
    )
    jobs = fetch_remotive_jobs(search_terms=["Rust Engineer"], limit=10)
    assert jobs == []
    # Must query per search term cleanly without an extra unfiltered fallback call
    assert route.call_count == 1
    assert route.calls[0].request.url.params.get("search") == "Rust Engineer"


@respx.mock
def test_expanded_feed_and_ats_parsers():
    from app.services.ingestion.himalayas import HIMALAYAS_API_URL, fetch_himalayas_jobs
    from app.services.ingestion.jobicy import JOBICY_API_URL, fetch_jobicy_jobs
    from app.services.ingestion.remoteok import REMOTEOK_API_URL, fetch_remoteok_jobs
    from app.services.ingestion.smartrecruiters import SR_BOARD_URL, SR_DETAIL_URL, fetch_smartrecruiters_jobs
    from app.services.ingestion.themuse import THEMUSE_API_URL, fetch_themuse_jobs
    from app.services.ingestion.weworkremotely import WWR_FEEDS, fetch_weworkremotely_jobs

    respx.get(REMOTEOK_API_URL).mock(
        return_value=httpx.Response(
            200,
            json=[
                {"legal": "Notice"},
                {
                    "id": "99",
                    "position": "Python Backend Engineer",
                    "company": "RemoteScale",
                    "location": "Worldwide",
                    "tags": ["python", "fastapi"],
                    "description": "<p>Build distributed Python APIs.</p>",
                    "url": "https://remoteok.com/remote-jobs/99",
                    "salary_min": 140000,
                    "salary_max": 175000,
                },
            ],
        )
    )
    rok = fetch_remoteok_jobs(limit=10)
    assert len(rok) == 1
    assert rok[0].source == "remoteok"
    assert rok[0].title == "Python Backend Engineer"
    assert rok[0].is_remote is True

    respx.get(HIMALAYAS_API_URL).mock(
        return_value=httpx.Response(
            200,
            json={
                "jobs": [
                    {
                        "guid": "h1",
                        "title": "Platform Engineer",
                        "companyName": "CloudPeak",
                        "locationRestrictions": ["Remote"],
                        "categories": ["Engineering", "Backend"],
                        "description": "<p>Kubernetes & Go infrastructure.</p>",
                        "applicationLink": "https://himalayas.app/companies/cloudpeak/jobs/h1",
                    }
                ]
            },
        )
    )
    him = fetch_himalayas_jobs(limit=10)
    assert len(him) == 1
    assert him[0].source == "himalayas"
    assert him[0].company == "CloudPeak"

    respx.get(JOBICY_API_URL).mock(
        return_value=httpx.Response(
            200,
            json={
                "jobs": [
                    {
                        "id": 77,
                        "jobTitle": "Senior FastAPI Developer",
                        "companyName": "AsyncLabs",
                        "jobGeo": "Anywhere",
                        "jobDescription": "<p>FastAPI & PostgreSQL microservices.</p>",
                        "url": "https://jobicy.com/jobs/77",
                    }
                ]
            },
        )
    )
    jcy = fetch_jobicy_jobs(search_terms=["FastAPI"], limit=10)
    assert len(jcy) == 1
    assert jcy[0].source == "jobicy"

    rss_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0"><channel>
      <item>
        <title>DevFlow: Backend Python Engineer</title>
        <link>https://weworkremotely.com/remote-jobs/devflow-backend</link>
        <guid>wwr-1</guid>
        <description><![CDATA[<p>Build resilient PostgreSQL services.</p>]]></description>
        <region>Anywhere in the World</region>
      </item>
    </channel></rss>"""
    for feed_url in WWR_FEEDS:
        respx.get(feed_url).mock(return_value=httpx.Response(200, text=rss_xml))
    wwr = fetch_weworkremotely_jobs(limit=10)
    assert len(wwr) >= 1
    assert wwr[0].source == "weworkremotely"
    assert wwr[0].company == "DevFlow"
    assert wwr[0].title == "Backend Python Engineer"

    respx.get(THEMUSE_API_URL).mock(
        return_value=httpx.Response(
            200,
            json={
                "results": [
                    {
                        "id": 401,
                        "name": "Software Engineer, Data",
                        "company": {"name": "MuseData"},
                        "locations": [{"name": "Flexible / Remote"}],
                        "categories": [{"name": "Software Engineering"}],
                        "contents": "<p>Python ETL pipelines and SQL.</p>",
                        "refs": {"landing_page": "https://www.themuse.com/jobs/musedata/401"},
                    }
                ]
            },
        )
    )
    muse = fetch_themuse_jobs(limit=10)
    assert len(muse) == 1
    assert muse[0].source == "themuse"
    assert muse[0].is_remote is True

    respx.get(SR_BOARD_URL.format(company="acme")).mock(
        return_value=httpx.Response(
            200,
            json={
                "content": [
                    {
                        "id": "sr-1",
                        "name": "Staff Backend Engineer",
                        "company": {"name": "Acme Corp"},
                        "location": {"city": "Berlin", "country": "DE", "remote": True},
                        "department": {"label": "Engineering"},
                        "ref": "https://jobs.smartrecruiters.com/acme/sr-1",
                    }
                ]
            },
        )
    )
    respx.get(SR_DETAIL_URL.format(company="acme", posting_id="sr-1")).mock(
        return_value=httpx.Response(
            200,
            json={
                "jobAd": {
                    "sections": {
                        "jobDescription": {"text": "<p>Design high-volume Python APIs.</p>"},
                        "qualifications": {"text": "<p>5+ years PostgreSQL.</p>"},
                    }
                }
            },
        )
    )
    sr = fetch_smartrecruiters_jobs("acme", limit=10)
    assert len(sr) == 1
    assert sr[0].source == "smartrecruiters"
    assert "PostgreSQL" in sr[0].description_text


def test_jobspy_connector_parses_dataframe(monkeypatch):
    import pandas as pd
    from app.services.ingestion import jobspy_connector

    def fake_scrape_jobs(**kwargs):
        assert kwargs["site_name"] == ["linkedin"]
        return pd.DataFrame(
            [
                {
                    "id": "li-123",
                    "title": "Senior Python Engineer",
                    "company": "LinkCorp",
                    "location": "Remote, US",
                    "is_remote": True,
                    "job_url": "https://www.linkedin.com/jobs/view/123",
                    "description": "Python, FastAPI, PostgreSQL backend role.",
                    "min_amount": 150000,
                    "max_amount": 190000,
                    "currency": "USD",
                    "interval": "yearly",
                }
            ]
        )

    monkeypatch.setattr(jobspy_connector, "scrape_jobs", fake_scrape_jobs)
    jobs = jobspy_connector.fetch_jobspy_site(
        site="linkedin",
        search_terms=["Senior Python Engineer"],
        locations=["Remote"],
        remote_preference="remote",
        results_wanted=5,
    )
    assert len(jobs) == 1
    assert jobs[0].source == "linkedin"
    assert jobs[0].title == "Senior Python Engineer"
    assert jobs[0].company == "LinkCorp"
    assert jobs[0].is_remote is True
    assert "USD" in jobs[0].salary_text
