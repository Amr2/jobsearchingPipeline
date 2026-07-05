# JobSearchingPipeline

A locally runnable **hybrid job-search, ATS CV rating, and career tailoring pipeline** powered by:
- **Ported Antigravity Skills** (`.agents/skills/proficiently-*`) adapted from [`proficientlyjobs/proficiently-claude-skills`](https://github.com/proficientlyjobs/proficiently-claude-skills) (commit `9bc1f6fd`)
- **PostgreSQL 16 (Docker)** for relational persistence across candidate CVs (PDF/DOCX/LaTeX `.tex`/MD/TXT), search specs, manual runs, deduplicated jobs, ATS evaluations, tailored documents, tracker stages, and LinkedIn contacts
- **T3Code-Style Multi-Provider AI Hub** (`backend/app/services/providers/`) that automatically detects local CLI/service agents and also supports direct Cloud APIs with full model catalogs and live model discovery:
  - **Local CLIs & Services**: Google Antigravity (`agy`), Claude Code (`claude`), OpenAI Codex (`codex`), Gemini CLI (`gemini`), and Ollama (`http://localhost:11434`)
  - **Cloud APIs**: Google Gemini API (`google-genai`), Anthropic Claude API, and OpenAI / Compatible APIs
- **FastAPI + Deterministic Ingestion** (`Remotive`, `Arbeitnow`, `Greenhouse`, `Lever`, `Ashby`, plus manual job URLs & pasted JDs)
- **Local React + TypeScript Web UI** (`http://127.0.0.1:8000`)

---

## Architecture Overview

1. **Manual Trigger First**: Nothing scrapes or submits automatically in the background. You supply your **CV** (PDF, DOCX, **LaTeX `.tex`**, MD, or TXT — uploaded or pasted), **Desired Job Criteria** (roles, required/preferred skills, remote preference, dealbreakers, public sources, or specific wanted job URLs/JDs), and click **Run Pipeline Manually**.
2. **Deterministic + AI Hybrid Stages**:
   - **CV Parse** (extracts LaTeX/PDF/DOCX into ATS plain text while preserving `.tex` source, then structures roles & skills with the active AI provider)
   - **Ingest** (deterministic JSON APIs + manual URL/JD fetchers)
   - **Deduplicate** (URL canonicalization + SHA-256 `dedupe_hash` upsert into PostgreSQL `jobs`)
   - **Pre-filter** (keyword/remote/exclusion ranking; manual wanted jobs bypass filters)
   - **Network Match** (matches imported LinkedIn `Connections.csv` by normalized company name)
   - **ATS Rating** (deterministic section/metric/keyword pre-check + AI ATS scoring `0–100` with matched/missing keywords, strengths, gaps, formatting checks, and actionable suggestions)
3. **Tailoring (Markdown or LaTeX `.tex`) & Tracker**: Generate grounded, zero-fabrication tailored resumes (matching your `.tex` template or clean Markdown) and 250–350 word cover letters guided directly by `.agents/skills/proficiently-tailor-resume` and `.agents/skills/proficiently-cover-letter`, track application stages, and export CSVs.

---

## Quick Start (Local)

### Prerequisites
- Docker Desktop (running)
- Python 3.12+ & [`uv`](https://docs.astral.sh/uv/)
- Node.js 20+ & npm
- At least one AI backend:
  - A local authenticated CLI (`agy`, `claude`, `codex`, `gemini`) or local `ollama`, **or**
  - An API key for Gemini (`GEMINI_API_KEY`), Anthropic (`ANTHROPIC_API_KEY`), or OpenAI (`OPENAI_API_KEY`)

### 1. Configure `.env` (Optional for Local CLIs)
Copy `.env.example` to `.env` and set any API keys or custom CLI paths you want, or leave them blank and use the UI's **AI Providers** modal to inspect locally detected tools, refresh live model lists, and test connections.

### 2. Start PostgreSQL & Launch the Local App
From the repository root:
```powershell
.\scripts\run-local.ps1
```
Open **`http://127.0.0.1:8000`** in your browser.

---

## Ported Antigravity Skills (`.agents/skills/`)

See [PORTING_NOTES.md](PORTING_NOTES.md) for the complete mapping from upstream `proficiently-claude-skills` to Antigravity:
- `proficiently-setup`
- `proficiently-job-search`
- `proficiently-tailor-resume`
- `proficiently-cover-letter`
- `proficiently-network-scan`
- `proficiently-apply`
- `proficiently-jobsearch-telegram`

---

## Running Verification Tests

```powershell
cd backend
uv run pytest -v
```
```powershell
cd frontend
npx tsc --noEmit
npm run build
```
