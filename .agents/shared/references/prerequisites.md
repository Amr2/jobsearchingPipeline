# Prerequisites by Skill

Check that required data and services exist before proceeding. If any required dependency is missing, explain clearly and stop.

## Service Dependencies (Hybrid Pipeline)

| Dependency | Required For | Verification |
|------------|-------------|--------------|
| **Docker PostgreSQL (`postgres`)** | All pipeline persistence & tracker skills | `GET http://localhost:8000/api/health` (`database == "connected"`) |
| **Gemini API Key (`GEMINI_API_KEY`)** | CV parsing, ATS scoring, resume tailoring, cover letters | `GET http://localhost:8000/api/settings/gemini` or `.env` |
| **Antigravity `browser` subagent** | Interactive browser form filling (`proficiently-apply`) or JS-only pages | Invoke `invoke_subagent` with `TypeName="browser"`, `Model="flash"` |

## Candidate Data Requirements

| Data | setup | job-search | tailor-resume | cover-letter | network-scan | apply |
|------|:-----:|:----------:|:------------:|:------------:|:------------:|:-----:|
| **Candidate CV (`candidate_profiles`)** | — | Required | Required | Required | Required | Required |
| **Desired Job Criteria (`search_profiles`)** | — | Required | — | — | Required | — |
| **Work History Notes (`work_history_notes`)** | — | — | Recommended | Recommended | — | — |
| **LinkedIn Contacts (`network_contacts`)** | — | — | — | — | Required | — |
| **Application Form Answers (`data/proficiently/application-data.md`)** | — | — | — | — | — | Created if missing |

## Failure Messages

- **Candidate CV missing**: "Upload or paste your CV in the local Web UI (`http://localhost:8000`) or run the `proficiently-setup` skill first."
- **Desired Job Criteria missing**: "Set your target roles and skills in the Pipeline Workbench (`http://localhost:8000`) or run `proficiently-setup` first."
- **Gemini key missing**: "Set `GEMINI_API_KEY` in `.env` or configure it via Gemini Settings in the local UI before running AI evaluation or tailoring."
- **LinkedIn contacts missing**: "Import your `Connections.csv` in the Network & Skills tab (`http://localhost:8000`) or via `proficiently-network-scan` first."
- **Work history notes missing (tailor-resume / cover-letter)**: Warn that output will rely solely on the uploaded CV text, flag assumptions for review, and allow proceeding.
