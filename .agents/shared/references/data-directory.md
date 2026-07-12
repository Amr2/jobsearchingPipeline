# Data Directory & Database Resolution

In `jobsearchingPipeline`, structured state lives primarily in **PostgreSQL (via Docker Compose)** and the local **FastAPI backend (`http://localhost:8000`)**, with optional human-readable Markdown/CSV artifacts exported under `data/proficiently/` inside the workspace.

## Resolution Order

1. **PostgreSQL + Local API (Primary)**:
   - Candidate CV & work history notes → `candidate_profiles` table (`GET /api/profiles/candidate`)
   - Desired job criteria & sources → `search_profiles` table (`GET /api/profiles/search`)
   - Discovered & deduplicated jobs → `jobs` table (`GET /api/jobs`)
   - ATS evaluations & ratings → `ats_evaluations` table (`GET /api/jobs/{id}`)
   - Tailored resumes & cover letters → `tailored_artifacts` table (`GET /api/jobs/{id}/artifacts`)
   - Application tracker & notes → `applications` table (`GET /api/applications`)
   - LinkedIn connections → `network_contacts` table (`GET /api/network/contacts`)
2. **Workspace Artifact Directory (`DATA_DIR = ./data/proficiently/`)**:
   - Used for local file exports (tailored `.md` files, raw uploaded CV files, `application-data.md`, `linkedin-contacts.csv`, `telegram-config.md`).
   - Created automatically inside the workspace when needed (`data/` is gitignored so personal CV/contact data stays private).

## Recommended `DATA_DIR` Layout (Workspace Exports)

```text
data/proficiently/
├── resume/                   # Uploaded raw CV files (PDF/DOCX/MD)
├── jobs/                     # Exported per-job folders ([company-slug]-[date]/)
│   └── <slug>/
│       ├── posting.md
│       ├── resume.md
│       ├── cover-letter.md
│       └── applied.md
├── application-data.md       # Reusable ATS form field answers (name, phone, work auth, EEO)
├── linkedin-contacts.csv     # Optional local copy of Connections.csv
└── company-careers.json      # Optional cached careers URLs from network-scan
```
