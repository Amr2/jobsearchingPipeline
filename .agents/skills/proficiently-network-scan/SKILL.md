---
name: proficiently-network-scan
description: >-
  Import LinkedIn Connections.csv into PostgreSQL, match contacts against
  hiring companies in the job pipeline, and optionally resolve careers pages
  for network companies. Use when surfacing warm referral paths or scanning
  contacts' employers for open roles.
---

# Network Scan Skill

> **Priority hierarchy**: See `.agents/shared/references/priority-hierarchy.md` for conflict resolution.

Identify warm introduction paths by matching your LinkedIn contacts (`Connections.csv`) against companies in PostgreSQL, and optionally scan target contacts' companies for open ATS boards (Greenhouse, Lever, Ashby) or careers pages.

## Quick Start

- In the Web UI (`http://localhost:8000`), open **Network & Skills** and upload `Connections.csv` (automatically matches against all ingested jobs and feeds `warm_contacts_count` into pipeline runs).
- Or invoke this skill to proactively discover careers boards for your top contacts' companies and ingest their jobs into PostgreSQL.

## File Structure

- `scripts/resolve-careers.md` — Resolving careers URLs & ATS tokens via `search_web`
- `scripts/evaluate-company.md` — Scanning company boards and feeding matches into the pipeline

---

## Workflow

### Step 0: Check Prerequisites

Verify per `.agents/shared/references/prerequisites.md`:
- Backend + PostgreSQL running (`GET http://localhost:8000/api/health`).
- LinkedIn contacts imported via `POST /api/network/import-csv` (or upload `Connections.csv` in the UI). LinkedIn's standard 3-line preamble header is automatically stripped.

### Step 1: Deterministic Company Matching Against Pipeline Jobs

Call `GET http://localhost:8000/api/network/matches` (automatically executed as Stage 5 of every manual pipeline run).
- Uses normalized company matching (`network_matcher.py`, ignoring legal suffixes like `Inc`, `LLC`, `Ltd`, `Corp`, punctuation, and casing).
- Returns every job in PostgreSQL where you have 1+ LinkedIn contacts, including contact name, title, connection date, and profile URL.

### Step 2: Proactive Discovery of Contacts' Company Careers Boards (Optional)

When the user asks to scan additional companies from their network beyond the currently configured boards:
1. Pull contacts via `GET http://localhost:8000/api/network/contacts` and extract top unique companies (default 25, or user-specified limit).
2. Load cached entries from `data/proficiently/company-careers.json` if present (entries checked within 7 days are reused).
3. For uncached companies, follow [scripts/resolve-careers.md](./scripts/resolve-careers.md) using `search_web` (or parallel `research` subagents via `invoke_subagent`) to identify:
   - **Greenhouse board token** (`boards.greenhouse.io/{token}`)
   - **Lever handle** (`jobs.lever.co/{handle}`)
   - **Ashby board** (`jobs.ashbyhq.com/{board}`)
   - **Direct careers URL** or **Workday URL**
4. Save updated cache to `data/proficiently/company-careers.json`.

### Step 3: Ingest & ATS-Rate Network Company Openings

- For any discovered **Greenhouse, Lever, or Ashby** handles, add them to `SearchProfile.sources_config` (`POST /api/profiles/search`) and run `POST /api/pipeline/run` so the deterministic API connectors ingest, deduplicate, and Gemini ATS-rate every open role cleanly.
- For direct JS-only careers pages with no public ATS API, use [scripts/evaluate-company.md](./scripts/evaluate-company.md) with Antigravity's `browser` subagent and submit matching roles via `POST /api/jobs/manual`.

### Step 4: Present Warm Referral Matches

Display:
1. **Top Warm Matches** — Job title, company, ATS score, contact name & position, LinkedIn URL, direct apply URL.
2. **Discovered ATS Boards Added** — New Greenhouse/Lever/Ashby tokens added to `SearchProfile`.
3. **Next Steps** — Draft outreach or run `proficiently-tailor-resume` / `proficiently-cover-letter`.
