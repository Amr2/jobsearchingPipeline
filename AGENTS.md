# Workspace Instructions (`jobsearchingPipeline`)

This workspace combines two integrated layers:
1. **Antigravity Skills Layer (`.agents/skills/proficiently-*` & `.agents/shared/`)**: All 7 job-search skills ported from `proficientlyjobs/proficiently-claude-skills` and adapted for Antigravity.
2. **Hybrid Local Pipeline (`backend/` + `frontend/` + `docker-compose.yml`)**:
   - **PostgreSQL 16 (Docker)** persists candidate CVs, desired job search profiles, manual pipeline runs, deduplicated jobs, ATS evaluations/ratings, tailored resumes & cover letters, application statuses, and LinkedIn network contacts.
   - **Deterministic Python Stages** handle CV extraction (PDF/DOCX/LaTeX `.tex`/MD/TXT), public job board & ATS API ingestion (Remotive, Arbeitnow, Greenhouse, Lever, Ashby, plus manual URLs / pasted JDs), SHA-256 deduplication, keyword/remote pre-filtering, ATS formatting/keyword pre-checks, and LinkedIn `Connections.csv` company matching.
   - **T3Code-Style Multi-Provider AI Layer (`backend/app/services/providers/`)** auto-detects local CLI providers (`Antigravity agy`, `Claude Code`, `OpenAI Codex`, `Gemini CLI`, `Ollama`) and supports direct Cloud APIs (`Google Gemini`, `Anthropic Claude`, `OpenAI / Compatible`) with full live + curated model catalogs for CV parsing, ATS CV-vs-job rating (0–100), honest resume tailoring (Markdown or LaTeX `.tex`), and cover letter drafting directly guided by the ported `.agents/` skill prompts.
   - **Local Web UI (`http://localhost:8000`)** provides manual pipeline execution, CV/desired-job inputs, interactive ATS scoring breakdowns, tailoring/cover-letter generation, and tracker management.

## Ground Rules

- **Accuracy first**: Never fabricate experience, metrics, skills, or employment dates when tailoring resumes or writing cover letters.
- **Manual pipeline execution**: Do not run scheduled background scraping loops unless the user explicitly configures one; pipeline runs are triggered manually from the UI, API (`POST /api/pipeline/run`), or `proficiently-job-search`.
- **Browser safety**: Prefer deterministic API ingestion first; only use Antigravity's `browser` subagent when JS rendering or live ATS form filling (`proficiently-apply`) is required, and never bypass CAPTCHAs, auth walls, or submit forms without explicit user confirmation.
- **Data privacy**: Keep `.env` and `data/` uncommitted (gitignored).
