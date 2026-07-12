---
name: proficiently-setup
description: >-
  Onboard the candidate once by capturing their CV, desired job preferences,
  optional LinkedIn connections CSV, and work history interview notes into
  PostgreSQL and data/proficiently/. Use when setting up a new candidate
  profile or conducting a work history interview.
---

# Setup Skill

> **Priority hierarchy**: See `.agents/shared/references/priority-hierarchy.md` for conflict resolution.

One-time onboarding that configures your candidate profile, desired job search preferences, optional LinkedIn network contacts, and work history notes in PostgreSQL (`http://localhost:8000`) and `data/proficiently/`.

## Quick Start

- Run full onboarding interactively in Antigravity or via the **Pipeline Workbench** UI at `http://localhost:8000`.
- Say **"run proficiently-setup interview"** to skip straight to the work history interview once your CV is saved.

## File Structure

- `scripts/conduct-interview.md` — Deep-dive work history interview guide
- `.agents/shared/templates/profile.md` — Work history profile structure
- `.agents/shared/references/data-directory.md` — Database & workspace export resolution

---

## Workflow

### Step 0: Check What Is Already Configured

1. Check the local backend via `run_command` or `GET http://localhost:8000/api/profiles/candidate` and `GET http://localhost:8000/api/profiles/search` (or check `data/proficiently/`).
2. If the user specifically requested only the work history interview, skip to Step 4 (confirming a CV exists first).
3. If CV, preferences, and work history notes already exist, summarize what is configured and list the next available skills (`proficiently-job-search`, `proficiently-tailor-resume`, `proficiently-cover-letter`, `proficiently-network-scan`, `proficiently-apply`). Otherwise, run only the missing steps below.

### Step 1: Resume / CV Ingestion

Ask the user for their CV/resume (either via the Web UI upload/paste box or directly in chat):
- File upload (`.pdf`, `.docx`, `.md`, `.txt`) → store in PostgreSQL via `POST /api/profiles/candidate/upload` and optionally archive under `data/proficiently/resume/`.
- Pasted text → store via `POST /api/profiles/candidate` and optionally `data/proficiently/resume/resume.md`.

Optionally trigger Gemini CV parsing (`POST /api/profiles/candidate/{id}/parse`) when `GEMINI_API_KEY` is configured, then summarize the extracted name, most recent role, and top skills.

### Step 2: Desired Job Preferences

Ask the user in one concise prompt (using `ask_question` or direct chat if open-ended):

> "What kind of roles are you targeting? Share your desired job titles, must-have skills, preferred skills, target locations or remote preference, and any keywords/company types to exclude."

Save the structured preferences into PostgreSQL (`POST /api/profiles/search`) and optionally `data/proficiently/preferences.md`:

```markdown
# Job Preferences

## Target Roles
- [parsed roles]

## Required Skills
- [parsed must-have skills]

## Preferred Skills
- [parsed nice-to-have skills]

## Location & Remote Preference
- [locations / remote / hybrid / onsite]

## Excluded Keywords / Dealbreakers
- [parsed exclusions]
```

### Step 3: LinkedIn Contacts (Optional)

If `network_contacts` is empty in PostgreSQL (`GET /api/network/contacts`), ask whether the user wants to import their LinkedIn `Connections.csv`:

1. Go to `linkedin.com/mypreferences/d/download-my-data`
2. Select **Connections** and request the archive
3. Download the ZIP and extract `Connections.csv`
4. Upload it in the **Network & Skills** tab at `http://localhost:8000` or via `POST /api/network/import-csv` (and optionally copy to `data/proficiently/linkedin-contacts.csv`).

Report the imported contact count. If skipped, move on.

### Step 4: Work History Interview

Follow [scripts/conduct-interview.md](./scripts/conduct-interview.md) to conduct a conversational interview covering each role on the CV, most recent first:
1. Context and mandate at the company
2. Key quantified accomplishments (Situation, Action, Result)
3. Scope, challenges, team leadership, and transition context

Keep it conversational and focused on recent or high-impact roles. Save the compiled notes into `work_history_notes` on the active `CandidateProfile` (`POST /api/profiles/candidate`) and optionally `data/proficiently/profile.md` using `.agents/shared/templates/profile.md`.

### Step 5: Summary & Next Steps

Present a clear summary of:
- Saved CV & parsed profile status
- Active desired job preferences (`SearchProfile`)
- LinkedIn contacts imported (or skipped)
- Work history interview notes stored
- Next recommended actions: open `http://localhost:8000` and click **Run Pipeline Manually**, or invoke `proficiently-job-search`, `proficiently-tailor-resume`, or `proficiently-cover-letter`.
