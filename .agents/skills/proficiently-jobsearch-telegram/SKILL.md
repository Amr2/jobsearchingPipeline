---
name: proficiently-jobsearch-telegram
description: >-
  Optional Telegram bot integration for checking pipeline status, sending job
  URLs to trigger ATS evaluation, or running manual searches via chat. Use when
  configuring or running Telegram-driven job search triggers on Antigravity.
---

# Job Search Telegram Assistant (Antigravity Adaptation)

Optional Telegram bot interface connecting your mobile chat to the local `jobsearchingPipeline` API (`http://localhost:8000`).

> **Note on Triggering**: By default, `jobsearchingPipeline` runs **manually** via the local Web UI or API. If you want periodic polling in Antigravity, use the built-in `/schedule` or `/automation` workflow (instead of Claude Code's `/loop` syntax).

## First-Time Setup

1. Create a bot via **@BotFather** in Telegram (`/newbot`) to obtain a bot token.
2. Send one message to your bot, then fetch your chat ID via `run_command`:
   ```powershell
   Invoke-RestMethod "https://api.telegram.org/bot<TOKEN>/getUpdates"
   ```
3. Store credentials locally in `data/proficiently/telegram-config.md` (inside gitignored `data/`) — never commit secrets to git.
4. Maintain polling cursor and pending confirmations in `data/proficiently/telegram-state.md`.

## Supported Chat Commands

On each manual run or Antigravity `/schedule` tick, poll `getUpdates?offset=<last_update_id+1>` and route messages to the local FastAPI backend:

- **Job URL** (e.g., Greenhouse, Lever, Ashby, or direct URL):
  - Call `POST http://localhost:8000/api/jobs/manual` with `{ "url": "..." }` and trigger ATS scoring (`POST /api/jobs/{id}/evaluate`).
  - Reply in Telegram with the ATS Overall Rating (0–100), recommendation tier, top matched/missing keywords, and whether warm contacts exist.
- **`search <keywords>`**:
  - Call `POST http://localhost:8000/api/pipeline/run` (with the active `SearchProfile` + extra keywords) and send back the top 5 ATS-rated matches.
- **`tailor <job_id or url>`**:
  - Call `POST http://localhost:8000/api/jobs/{id}/tailor-resume` and send key tailoring notes + saved link.
- **`status`**:
  - Query `GET http://localhost:8000/api/applications` and send counts by status (`discovered`, `shortlisted`, `tailored`, `applied`, `interviewing`).
- **Any other text**:
  - Append as a timestamped note in `data/proficiently/telegram-inbox.md`.

## Safety & Confirmation Rules

- Never submit an external job application from Telegram without explicit user confirmation (require two-step review via `proficiently-apply` in the UI/browser).
- Exit quietly if `getUpdates` returns zero new messages.
- Never commit `telegram-config.md` or bot tokens.
