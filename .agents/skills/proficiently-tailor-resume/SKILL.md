---
name: proficiently-tailor-resume
description: >-
  Rewrite and optimize the candidate's CV for a specific job description using
  Gemini while preserving 100% factual accuracy. Use when tailoring a resume for
  a discovered or manually supplied job posting.
---

# Resume Tailoring Skill

> **Priority hierarchy**: See `.agents/shared/references/priority-hierarchy.md` for conflict resolution.

Create compelling, ATS-aligned tailored resumes grounded strictly in the candidate's real CV and work history notes.

## Quick Start

- In the Web UI (`http://localhost:8000`), open any job in **ATS Ratings & Jobs**, go to the **Tailored Resume** tab, and click **Generate Tailored Resume with Gemini**.
- Or call `POST http://localhost:8000/api/jobs/{job_id}/tailor-resume`.

## File Structure

- `scripts/tailor-resume.md` — Core tailoring principles, style constraints, and accuracy checklist (loaded dynamically by `gemini_provider.py`).

---

## Workflow

### Step 0: Check Prerequisites

Verify per `.agents/shared/references/prerequisites.md` that a `CandidateProfile` CV and target `Job` exist in PostgreSQL (or fetch/paste the JD first via `POST /api/jobs/manual`).

### Step 1: Retrieve Job Details

If starting from a URL not yet in PostgreSQL:
1. Call `POST http://localhost:8000/api/jobs/manual` with `{ "url": "..." }` (uses deterministic Greenhouse/Lever/Ashby APIs or HTML extraction).
2. If blocked or JS-only, either delegate to Antigravity's `browser` subagent (`invoke_subagent`, `TypeName="browser"`, `Model="flash"`) to extract the posting text or ask the user to paste the job description directly.

### Step 2: Analyze Match & ATS Gaps

Review the latest `ATSEvaluation` (`GET /api/jobs/{job_id}`):
1. Level alignment (IC vs. manager/director/executive)
2. Matched requirements and strongest evidence from CV & `work_history_notes`
3. Missing keywords and ATS formatting checks — identify which gaps can be addressed by truthfully surfacing/reframing existing experience and which must NOT be fabricated
4. 2–3 sentence candidate narrative for the summary

### Step 3: Generate Tailored Resume with Gemini

Execute `POST http://localhost:8000/api/jobs/{job_id}/tailor-resume` (or apply [scripts/tailor-resume.md](./scripts/tailor-resume.md) directly).

**Strict Accuracy & Style Rules (CRITICAL):**
- ONLY use facts explicitly present in the original CV, `work_history_notes`, or user corrections.
- NEVER invent skills, metrics, employers, job titles, dates, or inflated scope.
- NEVER use em dashes (`—`); use commas, periods, colons, semicolons, or parentheses.
- Kill AI clichés ("leveraging", "showcasing", "demonstrating ability to", "with a track record of", "cross-functional, data-driven, customer-centric").
- Summaries must be 2–3 concise sentences (under 20 words each).
- Keep total length clean and scannable (within 2 pages).

### Step 4: Save & Critique

The backend stores the result in PostgreSQL `tailored_artifacts` (`artifact_type="tailored_resume"`). Optionally export a Markdown copy to `data/proficiently/jobs/<slug>/resume.md`.

Before presenting, review sentence-by-sentence per [scripts/tailor-resume.md](./scripts/tailor-resume.md):
- Verify every bullet maps directly to a real fact in the source CV/notes.
- Highlight any missing job keywords that the candidate genuinely lacks (do not fabricate them!).

### Step 5: Persist User Corrections

If the user corrects any fact (dates, scope, title, domain), immediately update `candidate_profiles.work_history_notes` or `raw_cv_text` via `POST /api/profiles/candidate` so future ATS evaluations and tailoring inherit the fix.

---

## Response Format

1. **Tailored Resume** — clean Markdown, or a compilable LaTeX (.tex) document when the CV is LaTeX or LaTeX is requested
2. **Key Changes Made** — bullets reordered/reframed and missing keywords left unfabricated
3. **What's Next** — suggest `proficiently-cover-letter` or reviewing in the Web UI
