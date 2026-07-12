# Porting Notes: `proficiently-claude-skills` → Antigravity + Hybrid Pipeline

- **Upstream Source**: https://github.com/proficientlyjobs/proficiently-claude-skills
- **Upstream Commit SHA**: `9bc1f6fd7af532fe0cd4a1843e06ab2b474d0d53` (branch `main`, MIT License)
- **Snapshot Location**: `vendor/proficiently-claude-skills/` (read-only upstream snapshot; `.git` stripped, documented in `UPSTREAM_REF.md`)
- **Ported Antigravity Location**: `.agents/skills/proficiently-*` and `.agents/shared/`

## Ported Skills Inventory (7 / 7)

| Upstream Skill | Ported Antigravity Skill | Role in Hybrid `jobsearchingPipeline` |
|---|---|---|
| `skills/setup` | `.agents/skills/proficiently-setup/SKILL.md` + `scripts/conduct-interview.md` | Onboarding CV, desired jobs, LinkedIn CSV, and work history notes into PostgreSQL (`candidate_profiles`, `search_profiles`, `network_contacts`) |
| `skills/job-search` | `.agents/skills/proficiently-job-search/SKILL.md` + `scripts/evaluate-jobs.md` + `assets/templates/*` | Manual pipeline trigger (`POST /api/pipeline/run`) combining deterministic APIs, deduplication, pre-filtering, and Gemini ATS CV scoring |
| `skills/tailor-resume` | `.agents/skills/proficiently-tailor-resume/SKILL.md` + `scripts/tailor-resume.md` | Powers `gemini_provider.tailor_resume()` (`POST /api/jobs/{id}/tailor-resume`) with strict zero-fabrication & readability rules |
| `skills/cover-letter` | `.agents/skills/proficiently-cover-letter/SKILL.md` + `scripts/write-cover-letter.md` | Powers `gemini_provider.generate_cover_letter()` (`POST /api/jobs/{id}/cover-letter`) with 250–350 word, hyphen-only, attribution-locked rubric |
| `skills/apply` | `.agents/skills/proficiently-apply/SKILL.md` + `scripts/fill-page.md` | Guides ATS form filling (Greenhouse, Lever, Workday) via Antigravity's `browser` subagent with mandatory pre-submit approval |
| `skills/network-scan` | `.agents/skills/proficiently-network-scan/SKILL.md` + `scripts/resolve-careers.md`, `evaluate-company.md` | Matches `Connections.csv` against hiring companies in PostgreSQL (`network_matcher.py`) + optionally resolves new Greenhouse/Lever/Ashby tokens |
| `skills/jobsearch-telegram` | `.agents/skills/proficiently-jobsearch-telegram/SKILL.md` | Optional Telegram command bridge routing messages to local FastAPI endpoints (`http://localhost:8000/api/...`) |

## Key Adaptations Made

1. **Frontmatter & Discovery**: Renamed skills to `proficiently-<name>` matching directory names under `.agents/skills/` with valid YAML `name` and `description` fields for Antigravity discovery.
2. **Claude-Specific Browser Extension Replaced**: Removed all `mcp__claude-in-chrome__*` tool references (`tabs_context_mcp`, `read_page`, `form_input`, `javascript_tool`, `get_page_text`, `upload_image`) and Claude Code `~/.claude/settings.json` permission blocks. Replaced job scraping with deterministic ATS/board JSON APIs + HTML fallback, and replaced interactive browser control with Antigravity's `browser` subagent (`invoke_subagent` `TypeName="browser"`).
3. **Claude Loop Replaced**: Replaced `/loop 1m /proficiently:jobsearch-telegram` with manual execution (matching the user's manual pipeline workflow) and documented Antigravity's `/schedule` / `/automation` option.
4. **Tool Mapping**: Mapped `Bash` → `run_command`, `Read`/`Glob`/`Grep` → `read_file`, `Write` → `write_file`, `Edit` → `edit_file`, `WebSearch` → `search_web`, `AskUserQuestion` → `ask_question`.
5. **Storage Upgraded to PostgreSQL (Docker)**: Replaced flat `~/.proficiently/` markdown logs as the primary store with relational PostgreSQL tables (`candidate_profiles`, `search_profiles`, `pipeline_runs`, `jobs`, `ats_evaluations`, `tailored_artifacts`, `applications`, `network_contacts`), while preserving optional workspace-local exports in `data/proficiently/`.
6. **Gemini Single Source of Truth**: `backend/app/services/skill_loader.py` reads `.agents/shared/references/fit-scoring.md`, `.agents/skills/proficiently-tailor-resume/SKILL.md`, and `.agents/skills/proficiently-cover-letter/SKILL.md` directly from disk so the Gemini backend stays aligned with the ported skills.
