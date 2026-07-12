---
name: proficiently-apply
description: >-
  Guide and assist filling job application forms on Greenhouse, Lever, and
  Workday using Antigravity's browser subagent, tailored resume, cover letter,
  and saved application answers while always requiring explicit user confirmation
  before submitting. Use when applying to a target job posting.
---

# Apply Skill

> **Priority hierarchy**: See `.agents/shared/references/priority-hierarchy.md` for conflict resolution.

Assist with filling out job applications on Greenhouse, Lever, and Workday using Antigravity's `browser` subagent (`TypeName="browser"`) paired with materials generated in `jobsearchingPipeline`.

## Quick Start

- Generate your tailored resume & cover letter first in the Web UI (`http://localhost:8000`) or via `proficiently-tailor-resume` / `proficiently-cover-letter`.
- Then invoke this skill with a job URL or job ID from PostgreSQL.

## File Structure

- `scripts/fill-page.md` — Browser subagent instructions for form filling
- `.agents/shared/references/ats-patterns.md` — Greenhouse, Lever, and Workday DOM patterns
- `.agents/shared/references/browser-setup.md` — Antigravity `browser` subagent rules

---

## Workflow

### Step 0: Check Prerequisites

Check `.agents/shared/references/prerequisites.md`:
- Candidate CV and job details exist (either in PostgreSQL `GET /api/jobs/{id}` or ingested via `POST /api/jobs/manual`).
- Load `data/proficiently/application-data.md` if present (created in Step 2 if missing).

### Step 1: Load Job & Materials

Fetch the job record, latest tailored resume (`tailored_resume`), and cover letter (`cover_letter`) from PostgreSQL (`GET /api/jobs/{id}` and `GET /api/jobs/{id}/artifacts`) or `data/proficiently/jobs/<slug>/`.
- If tailored resume is missing, recommend generating it first via `POST /api/jobs/{id}/tailor-resume`.
- Update tracker status to `tailored` if materials are ready.

### Step 2: Load or Build Reusable Application Answers

Read `data/proficiently/application-data.md`. If missing, extract contact info (First Name, Last Name, Email, Phone, City, Country, LinkedIn, GitHub/Portfolio) from the CV, ask the user via `ask_question` or chat to confirm work authorization, visa sponsorship, and EEO defaults (`Decline to self-identify`), and save to `data/proficiently/application-data.md`.

### Step 3: Scout the Application Form via Antigravity `browser` Subagent

Invoke Antigravity's `browser` subagent (`invoke_subagent` with `TypeName="browser"`, `Model="flash"`) to open the job application URL following `.agents/shared/references/ats-patterns.md`:
- **Lever**: Navigate to `/apply` or click `"APPLY FOR THIS JOB"`.
- **Greenhouse**: Check for `grnhse_iframe` and navigate to the direct `job-boards.greenhouse.io/embed/job_app` URL if embedded.
- **Workday**: If a sign-in/account creation screen appears, STOP immediately and ask the user to log in manually in the browser pane (never automate account creation or CAPTCHAs), then resume the subagent via `send_message`.

Ask the subagent to scan and return all form fields (label, input type, required flag) WITHOUT clicking Submit.

### Step 4: One-Shot User Approval

Present a single consolidated summary of proposed answers for every field (from `application-data.md`, tailored resume/cover letter text, and safe defaults) plus any ambiguous custom questions. Ask the user once for approval or edits, and cache approved custom answers in `data/proficiently/application-data.md`.

### Step 5: Stage Files & Fill Form

1. Export the tailored resume / cover letter files if needed and stage uploadable files under `<Artifact Directory Path>/browser_sandbox/uploads/<filename>` (passing the bare `<filename>` to the `browser` subagent per Antigravity's upload convention), or tell the user if manual file attachment is required.
2. Resume the existing `browser` subagent via `send_message` with instructions from [scripts/fill-page.md](./scripts/fill-page.md) to populate all approved fields and STOP before Submit.

### Step 6: Mandatory Human Confirmation Before Submit

1. Inspect the subagent's screenshot/summary of the filled review page.
2. **Never click Submit / Send Application automatically.** Ask the user for explicit confirmation, or let the user click Submit directly.

### Step 7: Update PostgreSQL Application Tracker

After submission (or saving as draft):
- Call `PATCH http://localhost:8000/api/applications/{job_id}` to set `status = "applied"`, `applied_at` timestamp, and application notes.
- Optionally write `data/proficiently/jobs/<slug>/applied.md`.
