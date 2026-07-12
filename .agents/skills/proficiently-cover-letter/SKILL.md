---
name: proficiently-cover-letter
description: >-
  Write a natural, human-sounding, strictly factual cover letter tailored to a
  specific job posting using Gemini and the candidate's CV or tailored resume.
  Use when generating or iterating on a cover letter for a target role.
---

# Cover Letter Skill

> **Priority hierarchy**: See `.agents/shared/references/priority-hierarchy.md` for conflict resolution.

Write natural, persuasive cover letters grounded strictly in the candidate's CV, tailored resume, and work history notes.

## Quick Start

- In the Web UI (`http://localhost:8000`), open any job in **ATS Ratings & Jobs**, select **Cover Letter**, and click **Generate Cover Letter with Gemini**.
- Or call `POST http://localhost:8000/api/jobs/{job_id}/cover-letter`.

## File Structure

- `scripts/write-cover-letter.md` — Cover letter writing rubric, tone rules, and mandatory quality checklist (loaded dynamically by `gemini_provider.py`).

---

## Workflow

### Step 0: Check Prerequisites

Verify per `.agents/shared/references/prerequisites.md` that a `CandidateProfile` CV and target `Job` exist in PostgreSQL (`GET /api/profiles/candidate`, `GET /api/jobs/{job_id}`).

### Step 1: Gather Materials

Load for the target job:
- Job description (`jobs.description_text`, `jobs.title`, `jobs.company`)
- Latest tailored resume for this job (`tailored_artifacts` where `artifact_type="tailored_resume"`), if generated
- Original CV (`candidate_profiles.raw_cv_text`) and `work_history_notes`
- Latest `ATSEvaluation` (`matched_keywords`, `strengths`, `gaps`)

If starting from a new URL not yet in PostgreSQL, ingest it via `POST /api/jobs/manual` (or via Antigravity's `browser` subagent if JS-only).

### Step 2: Write the Cover Letter with Gemini

Call `POST http://localhost:8000/api/jobs/{job_id}/cover-letter` (or apply [scripts/write-cover-letter.md](./scripts/write-cover-letter.md)):
- Length: **250–350 words**
- Opening: `"Dear Hiring Manager,"`
- Closing: `"Regards, [Candidate Name]"`
- Punctuation: **Hyphens (`-`) only — NEVER em dashes (`—`)**
- Content: Connect 2–3 specific, verified measurable achievements directly to the employer's needs.
- Tense & Attribution Lock: Only use present tense for roles explicitly marked `Present`; never merge metrics across different employers.

### Step 3: Save & Present

Persist the output in PostgreSQL `tailored_artifacts` (`artifact_type="cover_letter"`), and optionally export to `data/proficiently/jobs/<slug>/cover-letter.md`.

Present:
1. **Cover Letter** — the full text
2. **Writing Notes** — which verified achievements were highlighted and why
3. **What's Next** — iterate on tone/focus or proceed to `proficiently-apply`
