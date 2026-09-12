"""Concurrent manual pipeline orchestrator: ingest -> dedupe -> strict match -> network -> concurrent ATS."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import threading
import traceback
from typing import Callable

from sqlalchemy import desc, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.orm.attributes import flag_modified

from app.models import (
    ATSEvaluation,
    Application,
    CandidateProfile,
    Job,
    PipelineRun,
    PipelineRunMatch,
    SearchProfile,
)
from app.schemas import PipelineRunRequest
from app.services.ats_precheck import run_ats_precheck
from app.services.gemini_provider import GeminiConfigError, LLMProviderProtocol
from app.services.ingestion.arbeitnow import fetch_arbeitnow_jobs
from app.services.ingestion.ashby import fetch_ashby_jobs
from app.services.ingestion.base import NormalizedJob
from app.services.ingestion.dedup import upsert_jobs
from app.services.ingestion.greenhouse import fetch_greenhouse_jobs
from app.services.ingestion.himalayas import fetch_himalayas_jobs
from app.services.ingestion.jobicy import fetch_jobicy_jobs
from app.services.ingestion.jobspy_connector import fetch_jobspy_site
from app.services.ingestion.lever import fetch_lever_jobs
from app.services.ingestion.manual import ingest_from_paste, ingest_from_url
from app.services.ingestion.prefilter import PrefilterMatch, prefilter_jobs
from app.services.ingestion.remoteok import fetch_remoteok_jobs
from app.services.ingestion.remotive import fetch_remotive_jobs
from app.services.ingestion.smartrecruiters import fetch_smartrecruiters_jobs
from app.services.ingestion.themuse import fetch_themuse_jobs
from app.services.ingestion.weworkremotely import fetch_weworkremotely_jobs
from app.services.network_matcher import build_company_contact_map, count_warm_contacts_for_job

_CANCEL_LOCK = threading.Lock()
_CANCEL_EVENTS: dict[int, threading.Event] = {}


def register_run_cancel_event(run_id: int) -> threading.Event:
    with _CANCEL_LOCK:
        ev = threading.Event()
        _CANCEL_EVENTS[run_id] = ev
        return ev


def request_run_cancel(run_id: int) -> bool:
    with _CANCEL_LOCK:
        ev = _CANCEL_EVENTS.get(run_id)
        if ev is None:
            return False
        ev.set()
        return True


def _clear_cancel_event(run_id: int) -> None:
    with _CANCEL_LOCK:
        _CANCEL_EVENTS.pop(run_id, None)


def _utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sync_stats(run: PipelineRun, stats: dict) -> None:
    run.stats = {
        **stats,
        "errors": list(stats.get("errors") or []),
        "source_counts": dict(stats.get("source_counts") or {}),
        "recent_evaluated": list(stats.get("recent_evaluated") or []),
    }
    flag_modified(run, "stats")


def _record_stage(
    db: Session,
    run: PipelineRun,
    stage: str,
    status: str,
    detail: str,
    stats: dict | None = None,
    *,
    replace_last_if_same: bool = False,
) -> None:
    logs = list(run.stage_logs or [])
    entry = {
        "stage": stage,
        "status": status,
        "detail": detail,
        "timestamp": _utc_iso(),
    }
    if replace_last_if_same and logs and logs[-1].get("stage") == stage:
        logs[-1] = entry
    else:
        logs.append(entry)
    run.current_stage = stage
    run.stage_logs = logs
    flag_modified(run, "stage_logs")
    if stats is not None:
        _sync_stats(run, stats)
    db.commit()


def evaluate_single_job(
    db: Session,
    *,
    candidate: CandidateProfile,
    search_profile: SearchProfile | None,
    job: Job,
    gemini_provider: LLMProviderProtocol,
    pipeline_run_id: int | None = None,
    warm_contacts_count: int | None = None,
) -> ATSEvaluation:
    """Run deterministic ATS precheck + AI ATS rating for one job and persist results."""
    req_skills = list(search_profile.required_skills or []) if search_profile else []
    det_checks = run_ats_precheck(
        candidate.raw_cv_text,
        job.description_text,
        required_skills=req_skills,
    )
    prefs_dict = (
        {
            "target_roles": search_profile.target_roles,
            "required_skills": search_profile.required_skills,
            "preferred_skills": search_profile.preferred_skills,
            "locations": search_profile.locations,
            "remote_preference": search_profile.remote_preference,
            "excluded_keywords": search_profile.excluded_keywords,
            "min_salary": search_profile.min_salary,
        }
        if search_profile
        else {}
    )

    ai_result = gemini_provider.evaluate_cv_ats(
        raw_cv_text=candidate.raw_cv_text,
        parsed_cv=candidate.parsed_cv_json,
        deterministic_checks=det_checks,
        job_title=job.title,
        company=job.company,
        location=job.location,
        is_remote=job.is_remote,
        salary_text=job.salary_text,
        description_text=job.description_text,
        search_preferences=prefs_dict,
    )

    if warm_contacts_count is None:
        cmap = build_company_contact_map(db, candidate.id)
        warm_contacts_count = len(count_warm_contacts_for_job(job, cmap))

    evaluation = ATSEvaluation(
        pipeline_run_id=pipeline_run_id,
        candidate_profile_id=candidate.id,
        job_id=job.id,
        overall_score=round(float(ai_result.overall_score), 1),
        ats_keyword_score=round(float(ai_result.ats_keyword_score), 1),
        skills_match_score=round(float(ai_result.skills_match_score), 1),
        experience_match_score=round(float(ai_result.experience_match_score), 1),
        ats_readability_score=round(float(ai_result.ats_readability_score), 1),
        recommendation=ai_result.recommendation,
        matched_keywords=ai_result.matched_keywords,
        missing_keywords=ai_result.missing_keywords,
        strengths=ai_result.strengths,
        gaps=ai_result.gaps,
        formatting_issues=ai_result.formatting_issues,
        suggestions=ai_result.suggestions,
        deterministic_checks=det_checks,
        rationale=ai_result.rationale,
        warm_contacts_count=warm_contacts_count,
        model_used=f"{getattr(gemini_provider, 'active_provider_id', 'gemini_api')}:{gemini_provider.model}"[:100],
    )
    db.add(evaluation)

    existing_app = db.scalar(
        select(Application).where(
            Application.candidate_profile_id == candidate.id,
            Application.job_id == job.id,
        )
    )
    if existing_app is None:
        db.add(
            Application(
                candidate_profile_id=candidate.id,
                job_id=job.id,
                status="discovered",
            )
        )

    db.commit()
    db.refresh(evaluation)
    return evaluation


def _build_ingestion_tasks(
    search_profile: SearchProfile,
    request: PipelineRunRequest,
) -> list[tuple[str, Callable[[], list[NormalizedJob]]]]:
    sources = search_profile.sources_config or {}
    search_terms = list(search_profile.target_roles or []) + list(request.extra_keywords or [])
    locations = list(search_profile.locations or [])
    remote_pref = search_profile.remote_preference or "any"
    country_indeed = str(sources.get("country_indeed") or "USA")
    hours_old = int(sources.get("hours_old") or 168)

    tasks: list[tuple[str, Callable[[], list[NormalizedJob]]]] = []

    # Major multi-platform boards via JobSpy (default off unless enabled, except linkedin/indeed default on)
    for site_key, default_enabled in (
        ("linkedin", True),
        ("indeed", True),
        ("glassdoor", False),
        ("zip_recruiter", False),
        ("google", False),
        ("bayt", False),
    ):
        cfg_key = "google_jobs" if site_key == "google" else site_key
        if sources.get(cfg_key, default_enabled):
            tasks.append(
                (
                    site_key,
                    lambda s=site_key: fetch_jobspy_site(
                        site=s,
                        search_terms=search_terms,
                        locations=locations,
                        remote_preference=remote_pref,
                        country_indeed=country_indeed,
                        hours_old=hours_old,
                    ),
                )
            )

    if sources.get("remotive", True):
        tasks.append(("remotive", lambda: fetch_remotive_jobs(search_terms=search_terms)))
    if sources.get("arbeitnow", True):
        tasks.append(("arbeitnow", lambda: fetch_arbeitnow_jobs()))
    if sources.get("remoteok", True):
        tasks.append(("remoteok", lambda: fetch_remoteok_jobs()))
    if sources.get("himalayas", True):
        tasks.append(("himalayas", lambda: fetch_himalayas_jobs()))
    if sources.get("jobicy", True):
        tasks.append(("jobicy", lambda: fetch_jobicy_jobs(search_terms=search_terms)))
    if sources.get("weworkremotely", True):
        tasks.append(("weworkremotely", lambda: fetch_weworkremotely_jobs()))
    if sources.get("themuse", False):
        tasks.append(("themuse", lambda: fetch_themuse_jobs()))

    for board in sources.get("greenhouse_boards") or []:
        tasks.append((f"greenhouse:{board}", lambda b=board: fetch_greenhouse_jobs(b)))
    for company in sources.get("lever_companies") or []:
        tasks.append((f"lever:{company}", lambda c=company: fetch_lever_jobs(c)))
    for board in sources.get("ashby_boards") or []:
        tasks.append((f"ashby:{board}", lambda b=board: fetch_ashby_jobs(b)))
    for company in sources.get("smartrecruiters_companies") or []:
        tasks.append((f"smartrecruiters:{company}", lambda c=company: fetch_smartrecruiters_jobs(c)))

    for url in request.manual_urls or []:
        if url.strip():
            tasks.append((f"manual_url:{url.strip()}", lambda u=url: [ingest_from_url(u)]))

    return tasks


def execute_pipeline_run(
    db: Session,
    run: PipelineRun,
    request: PipelineRunRequest,
    gemini_provider: LLMProviderProtocol,
) -> PipelineRun:
    """Execute all pipeline stages with concurrent ingestion and concurrent ATS evaluation."""
    cancel_event = register_run_cancel_event(run.id)
    worker_session_factory = sessionmaker(
        bind=db.get_bind(),
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )
    stats: dict = {
        "fetched": 0,
        "deduped_new": 0,
        "deduped_existing": 0,
        "cached_pool_checked": 0,
        "matched": 0,
        "prefiltered_out": 0,
        "selected_for_ats": 0,
        "evaluated": 0,
        "network_matched_jobs": 0,
        "source_counts": {},
        "recent_evaluated": [],
        "errors": [],
    }

    try:
        run.status = "running"
        _sync_stats(run, stats)
        db.commit()

        candidate = db.get(CandidateProfile, run.candidate_profile_id)
        search_profile = db.get(SearchProfile, run.search_profile_id)
        if candidate is None or search_profile is None:
            raise ValueError("CandidateProfile or SearchProfile not found for PipelineRun.")

        # Stage 1: CV Parse (if missing and AI provider is ready)
        provider_label = f"{getattr(gemini_provider, 'active_provider_name', 'AI Provider')} ({gemini_provider.model})"
        if not candidate.parsed_cv_json:
            if gemini_provider.is_configured:
                _record_stage(db, run, "cv_parse", "running", f"Parsing CV with {provider_label}...")
                try:
                    parsed = gemini_provider.parse_cv(candidate.raw_cv_text)
                    candidate.parsed_cv_json = parsed.model_dump()
                    if not candidate.full_name and parsed.full_name:
                        candidate.full_name = parsed.full_name[:200]
                    if not candidate.email and parsed.email:
                        candidate.email = parsed.email[:255]
                    if not candidate.phone and parsed.phone:
                        candidate.phone = parsed.phone[:100]
                    if not candidate.location and parsed.location:
                        candidate.location = parsed.location[:200]
                    db.commit()
                    _record_stage(
                        db,
                        run,
                        "cv_parse",
                        "done",
                        f"Extracted {len(parsed.skills)} skills and {len(parsed.roles)} roles.",
                        replace_last_if_same=True,
                    )
                except Exception as exc:
                    stats["errors"].append(f"CV parse skipped: {exc}")
                    _record_stage(
                        db,
                        run,
                        "cv_parse",
                        "warning",
                        f"CV parse skipped: {exc}",
                        replace_last_if_same=True,
                    )
            else:
                _record_stage(
                    db,
                    run,
                    "cv_parse",
                    "skipped",
                    "No AI provider connected yet; proceeding with deterministic CV skill extraction.",
                )
        else:
            _record_stage(db, run, "cv_parse", "done", "Using cached parsed CV profile.")

        if cancel_event.is_set():
            run.status = "cancelled"
            run.finished_at = datetime.now(timezone.utc)
            _record_stage(db, run, "cancelled", "warning", "Run cancelled by user.", stats=stats)
            return run

        # Stage 2: Concurrent Multi-Platform Ingestion
        tasks = _build_ingestion_tasks(search_profile, request)
        _record_stage(
            db,
            run,
            "ingest",
            "running",
            f"Fetching concurrently across {len(tasks)} enabled source(s)...",
        )
        fetched_items: list[NormalizedJob] = []

        for paste_item in request.manual_jobs or []:
            fetched_items.append(ingest_from_paste(paste_item))
            stats["source_counts"]["manual_paste"] = stats["source_counts"].get("manual_paste", 0) + 1

        if tasks:
            with ThreadPoolExecutor(max_workers=min(8, max(1, len(tasks)))) as pool:
                future_map = {pool.submit(fn): name for name, fn in tasks}
                for fut in as_completed(future_map):
                    src_name = future_map[fut]
                    try:
                        items = fut.result()
                        fetched_items.extend(items)
                        stats["source_counts"][src_name] = len(items)
                    except Exception as exc:
                        stats["source_counts"][src_name] = 0
                        stats["errors"].append(f"{src_name} ingestion notice: {exc}")
                    stats["fetched"] = len(fetched_items)
                    _record_stage(
                        db,
                        run,
                        "ingest",
                        "running",
                        f"Fetched {len(fetched_items)} raw postings across {len(stats['source_counts'])}/{len(tasks)} sources...",
                        stats=stats,
                        replace_last_if_same=True,
                    )

        stats["fetched"] = len(fetched_items)
        _record_stage(
            db,
            run,
            "ingest",
            "done",
            f"Fetched {len(fetched_items)} raw postings across configured platforms.",
            stats=stats,
            replace_last_if_same=True,
        )

        # Stage 3: Deduplication & Archival PostgreSQL Upsert (preserve ALL fetched jobs)
        _record_stage(db, run, "deduplicate", "running", "Archiving & deduplicating postings into PostgreSQL...")
        upserted_jobs, new_count, existing_count = upsert_jobs(
            db, fetched_items, pipeline_run_id=run.id
        )
        stats["deduped_new"] = new_count
        stats["deduped_existing"] = existing_count
        _record_stage(
            db,
            run,
            "deduplicate",
            "done",
            f"Archived {new_count} new jobs ({existing_count} already in database).",
            stats=stats,
            replace_last_if_same=True,
        )

        # Stage 4: Strict CV + Desired-Job Matching
        sources_cfg = search_profile.sources_config or {}
        include_cached = (
            request.include_cached_db_jobs
            if request.include_cached_db_jobs is not None
            else bool(sources_cfg.get("include_cached_db_jobs", True))
        )

        candidate_pool: list[Job] = list(upserted_jobs)
        seen_pool_ids = {j.id for j in candidate_pool}
        if include_cached:
            evaluated_ids = set(
                db.scalars(
                    select(ATSEvaluation.job_id).where(
                        ATSEvaluation.candidate_profile_id == candidate.id
                    )
                ).all()
            )
            cached_rows = db.scalars(
                select(Job).order_by(desc(Job.created_at)).limit(400)
            ).all()
            for cj in cached_rows:
                if cj.id not in seen_pool_ids and cj.id not in evaluated_ids:
                    candidate_pool.append(cj)
                    seen_pool_ids.add(cj.id)

        stats["cached_pool_checked"] = len(candidate_pool)
        _record_stage(
            db,
            run,
            "prefilter",
            "running",
            f"Strictly matching {len(candidate_pool)} archived/fetched jobs against CV & Desired Jobs...",
            stats=stats,
        )

        matches: list[PrefilterMatch]
        matches, filtered_out = prefilter_jobs(
            candidate_pool,
            search_profile,
            candidate=candidate,
            extra_keywords=request.extra_keywords,
            max_jobs_override=request.max_jobs_to_evaluate,
        )
        stats["prefiltered_out"] = filtered_out
        stats["matched"] = len(matches)
        stats["selected_for_ats"] = len(matches)

        for m in matches:
            db.add(
                PipelineRunMatch(
                    pipeline_run_id=run.id,
                    candidate_profile_id=candidate.id,
                    search_profile_id=search_profile.id,
                    job_id=m.job.id,
                    relevance_score=m.relevance_score,
                    matched_role_terms=m.matched_role_terms,
                    matched_required_skills=m.matched_required_skills,
                    matched_cv_skills=m.matched_cv_skills,
                    status="queued",
                )
            )
        db.commit()

        match_detail = (
            f"Matched {len(matches)} strict CV + Desired Job posting(s) ({filtered_out} unrelated archived in DB)."
            if matches
            else f"0 matched jobs met your CV & Desired Job criteria ({filtered_out} raw postings archived in DB for other pipelines)."
        )
        _record_stage(
            db,
            run,
            "prefilter",
            "done",
            match_detail,
            stats=stats,
            replace_last_if_same=True,
        )

        # Stage 5: Network Contact Matching
        _record_stage(db, run, "network_match", "running", "Matching LinkedIn contacts by company...")
        contact_map = build_company_contact_map(db, candidate.id)
        warm_counts: dict[int, int] = {}
        matched_jobs_count = 0
        for m in matches:
            found = count_warm_contacts_for_job(m.job, contact_map)
            warm_counts[m.job.id] = len(found)
            if found:
                matched_jobs_count += 1
        stats["network_matched_jobs"] = matched_jobs_count
        _record_stage(
            db,
            run,
            "network_match",
            "done",
            f"Found warm contacts at {matched_jobs_count} of {len(matches)} matched jobs.",
            stats=stats,
            replace_last_if_same=True,
        )

        # Stage 6: Concurrent ATS Evaluation
        if not matches:
            _record_stage(
                db,
                run,
                "ats_evaluate",
                "skipped",
                "0 matched jobs to evaluate — all fetched postings remain archived in PostgreSQL.",
            )
        elif not gemini_provider.is_configured:
            msg = (
                "Active AI provider is not configured/authenticated yet. Matched jobs were saved "
                "to PostgreSQL, but ATS CV rating requires connecting Antigravity, Claude, Codex, "
                "Ollama, or an API key in AI Providers."
            )
            stats["errors"].append(msg)
            _record_stage(db, run, "ats_evaluate", "error", msg, stats=stats)
        else:
            concurrency = max(
                1,
                min(6, int(request.concurrency or sources_cfg.get("concurrency") or 3)),
            )
            _record_stage(
                db,
                run,
                "ats_evaluate",
                "running",
                f"Evaluating {len(matches)} matched job(s) concurrently ({concurrency} workers) via {provider_label}...",
                stats=stats,
            )

            evaluated_count = 0

            def _eval_worker(job_id: int, warm_cnt: int) -> tuple[int, str, str, float, str]:
                if cancel_event.is_set():
                    raise RuntimeError("Run cancelled")
                w_db = worker_session_factory()
                try:
                    match_row = w_db.scalar(
                        select(PipelineRunMatch).where(
                            PipelineRunMatch.pipeline_run_id == run.id,
                            PipelineRunMatch.job_id == job_id,
                        )
                    )
                    if match_row is not None:
                        match_row.status = "evaluating"
                        w_db.commit()

                    w_cand = w_db.get(CandidateProfile, candidate.id)
                    w_sp = w_db.get(SearchProfile, search_profile.id)
                    w_job = w_db.get(Job, job_id)
                    if w_cand is None or w_job is None:
                        raise ValueError("Missing candidate or job inside worker")

                    ev = evaluate_single_job(
                        w_db,
                        candidate=w_cand,
                        search_profile=w_sp,
                        job=w_job,
                        gemini_provider=gemini_provider,
                        pipeline_run_id=run.id,
                        warm_contacts_count=warm_cnt,
                    )
                    if match_row is not None:
                        match_row.status = "evaluated"
                        w_db.commit()
                    return (
                        w_job.id,
                        w_job.title,
                        w_job.company,
                        ev.overall_score,
                        ev.recommendation,
                    )
                except Exception:
                    match_row = w_db.scalar(
                        select(PipelineRunMatch).where(
                            PipelineRunMatch.pipeline_run_id == run.id,
                            PipelineRunMatch.job_id == job_id,
                        )
                    )
                    if match_row is not None:
                        match_row.status = "failed"
                        w_db.commit()
                    raise
                finally:
                    w_db.close()

            with ThreadPoolExecutor(max_workers=min(concurrency, len(matches))) as pool:
                fut_map = {
                    pool.submit(_eval_worker, m.job.id, warm_counts.get(m.job.id, 0)): m.job
                    for m in matches
                }
                for fut in as_completed(fut_map):
                    job_obj = fut_map[fut]
                    try:
                        jid, jtitle, jcompany, oscore, rec = fut.result()
                        evaluated_count += 1
                        stats["evaluated"] = evaluated_count
                        recent = list(stats.get("recent_evaluated") or [])
                        recent.insert(
                            0,
                            {
                                "job_id": jid,
                                "title": jtitle,
                                "company": jcompany,
                                "overall_score": oscore,
                                "recommendation": rec,
                            },
                        )
                        stats["recent_evaluated"] = recent[:10]
                        _record_stage(
                            db,
                            run,
                            "ats_evaluate",
                            "running",
                            f"Rated {evaluated_count}/{len(matches)} matched jobs concurrently...",
                            stats=stats,
                            replace_last_if_same=True,
                        )
                    except GeminiConfigError as exc:
                        stats["errors"].append(str(exc))
                        cancel_event.set()
                    except Exception as exc:
                        if not cancel_event.is_set():
                            stats["errors"].append(
                                f"ATS eval failed for '{job_obj.title}' ({job_obj.company}): {exc}"
                            )

            final_stage_status = "done" if evaluated_count > 0 or not matches else "error"
            _record_stage(
                db,
                run,
                "ats_evaluate",
                final_stage_status,
                f"Completed concurrent ATS ratings ({provider_label}) for {evaluated_count}/{len(matches)} jobs.",
                stats=stats,
                replace_last_if_same=True,
            )

        if cancel_event.is_set() and run.status != "completed":
            run.status = "cancelled"
        else:
            run.status = "completed_with_errors" if stats["errors"] else "completed"
        run.finished_at = datetime.now(timezone.utc)
        _sync_stats(run, stats)
        db.commit()
        db.refresh(run)
        return run

    except Exception as exc:
        run.status = "failed"
        run.error_message = f"{exc}\n{traceback.format_exc()}"
        run.finished_at = datetime.now(timezone.utc)
        _sync_stats(run, stats)
        db.commit()
        db.refresh(run)
        return run
    finally:
        _clear_cancel_event(run.id)
