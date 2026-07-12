---
name: proficiently-job-search
description: >-
  Search for matching jobs across public ATS APIs, job feeds, or manual URLs,
  deduplicate postings in PostgreSQL, run ATS CV rating via Gemini, and match
  LinkedIn contacts. Use when finding jobs or manually running the pipeline.
---

# Job Search Skill

> **Priority hierarchy**: See `.agents/shared/references/priority-hierarchy.md` for conflict resolution.

Hybrid job discovery and ATS CV evaluation combining deterministic ingestion + PostgreSQL persistence + Gemini fit/ATS scoring, with optional interactive `browser` subagent fallback for JS-only sites.

## Quick Start

- Click **"Run Pipeline Manually"** in the Web UI (`http://localhost:8000`) or call `POST http://localhost:8000/api/pipeline/run`.
- Or ask Antigravity directly: **"Search for [keywords] jobs and rate my CV against them."**

## File Structure

- `scripts/evaluate-jobs.md` — Parallel/structured job evaluation guidelines
- `assets/templates/job-entry.md` — Markdown export format for job logs
- `assets/templates/job-history-init.md` — Initial Markdown log header
- `assets/templates/matching-rules.md` — Job matching rules template

---

## Workflow

### Step 0: Check Prerequisites

Verify via `.agents/shared/references/prerequisites.md` that:
1. Backend + PostgreSQL are healthy (`GET http://localhost:8000/api/health`).
2. An active `CandidateProfile` (CV text) and `SearchProfile` (desired job titles, skills, exclusions) exist.
3. `GEMINI_API_KEY` is configured for ATS CV scoring.

### Step 1: Load Context

Read the candidate's CV, `SearchProfile` criteria, and existing `jobs` / `network_contacts` from PostgreSQL (`GET /api/profiles/candidate`, `GET /api/profiles/search`) or `data/proficiently/`.

Extract search terms from:
1. Explicit keywords provided by the user
2. `target_roles` and `required_skills` in `SearchProfile`

### Step 2: Deterministic Ingestion (Primary)

Run the manual hybrid pipeline via `POST http://localhost:8000/api/pipeline/run` (using `run_command` or the Web UI). This deterministically fetches, normalizes, and deduplicates listings from:
- **Remotive** & **Arbeitnow** public JSON job feeds
- **Greenhouse**, **Lever**, and **Ashby** company board APIs configured in `SearchProfile.sources_config`
- **Specific wanted job URLs or pasted JDs** supplied by the user

#### Optional Browser Subagent Fallback (JS-only Boards)

Only when the user explicitly requests searching a JS-rendered board without a public API (such as `hiring.cafe`):
1. Invoke Antigravity's `browser` subagent (`invoke_subagent` with `TypeName="browser"`, `Model="flash"`).
2. Instruct the subagent to extract **only compact structured listing cards** (title, company, location, salary, employer URL) — never dump full page HTML.
3. Feed extracted job URLs or JDs into `POST http://localhost:8000/api/jobs/manual` (or include them in `POST /api/pipeline/run` as `manual_jobs`) so they enter PostgreSQL deduplication and Gemini ATS evaluation.

### Step 3: Deduplicate, Prefilter & ATS-Rate with Gemini

The pipeline executes these deterministic + AI stages automatically:
1. **Deduplicate**: Canonicalize URL, compute SHA-256 `dedupe_hash`, and upsert into PostgreSQL `jobs`.
2. **Pre-filter**: Drop postings matching `excluded_keywords`, enforce `remote_preference`/`locations`, rank by skill overlap, and cap batch size (`max_jobs_to_evaluate`). Manual jobs always bypass filtering.
3. **Network Match**: Cross-reference `jobs.company` against normalized `network_contacts.company_normalized`.
4. **ATS Pre-check + Gemini ATS Evaluation**: Run deterministic keyword/section checks (`ats_precheck.py`), then evaluate each job using Gemini (`gemini_provider.py`) grounded in `.agents/shared/references/fit-scoring.md` and [scripts/evaluate-jobs.md](./scripts/evaluate-jobs.md). Store scores (`overall_score`, `ats_keyword_score`, `skills_match_score`, `experience_match_score`, `ats_readability_score`, `recommendation`, `matched_keywords`, `missing_keywords`, `suggestions`) in `ats_evaluations`.

### Step 4: Present Ranked Results

Fetch ranked matches from `GET http://localhost:8000/api/jobs` and present:
- Overall ATS rating (0–100) + recommendation (`strong_apply`, `apply`, `stretch`, `skip`)
- Sub-scores (`ATS Keywords`, `Skills`, `Experience`, `Readability`)
- Top matched & missing keywords
- Any warm LinkedIn contacts at the company
- Direct apply URL

Optionally export a summary table to `data/proficiently/job-history.md` using [assets/templates/job-entry.md](./assets/templates/job-entry.md).

### Step 5: Next Steps & Preference Learning

Do NOT tailor resumes or draft cover letters inside `proficiently-job-search` — hand off to:
- `proficiently-tailor-resume` (or **"Generate Tailored Resume"** in UI)
- `proficiently-cover-letter` (or **"Generate Cover Letter"** in UI)
- `proficiently-apply` for guided ATS form filling

If the user gives feedback (e.g. "exclude crypto", "prefer remote"), update `SearchProfile` via `POST /api/profiles/search` immediately so future manual runs reflect it.
