# Browser & Ingestion Setup (Antigravity Adaptation)

Standard guidance for fetching job pages and interacting with web forms in Antigravity without Claude-specific browser extensions.

## 1. Prefer Deterministic Ingestion First

For job discovery and job-posting retrieval, **do not open a browser unless needed**:
1. Use the pipeline's deterministic HTTP ingestion API (`POST /api/pipeline/run` or `POST /api/jobs/manual`) which cleanly queries:
   - Remotive public JSON API
   - Arbeitnow public JSON API
   - Greenhouse public boards JSON API (`boards-api.greenhouse.io/v1/boards/{token}/jobs`)
   - Lever public postings JSON API (`api.lever.co/v0/postings/{company}`)
   - Ashby public job board API (`api.ashbyhq.com/posting-api/job-board/{board}`)
   - Direct URL HTTP fetch + HTML text extraction (with automatic ATS URL detection for Greenhouse/Lever/Ashby)
2. For static documentation or public URLs that fail HTML scraping, use `search_web` or ask the user to paste the raw job description into the UI.

## 2. When to Use Antigravity's `browser` Subagent

Use Antigravity's built-in `browser` subagent (`invoke_subagent` with `TypeName="browser"`, `Model="flash"`) ONLY when an interactive browser is genuinely required:
- JavaScript-rendered job boards with no public JSON endpoint (e.g., `hiring.cafe`)
- Interactive application form filling (`proficiently-apply` on Greenhouse, Lever, or Workday)

### Rules for Delegating to `browser` Subagent

- Define a concrete completion condition and structured extraction target in the prompt.
- Ask the subagent to extract **only the job posting container or form fields** (never dump huge multi-page raw text into context).
- **Respect security and user gates**:
  - Never ask the `browser` subagent to bypass a CAPTCHA, anti-bot gate, or authentication wall.
  - When login / Workday account creation or payment / final submission is reached, stop and ask the user to act directly in the UI, then resume via `send_message` with the same subagent `conversationId`.
- If a target URL is blocked or unreachable, report that clearly and ask the user to paste the job description directly into the local UI (`Pipeline` or `ATS Ratings & Jobs` tab).
