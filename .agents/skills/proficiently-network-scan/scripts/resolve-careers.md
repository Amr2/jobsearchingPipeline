# Careers Page & ATS Token Resolution Agent

Find official careers pages and ATS board identifiers for a batch of companies from LinkedIn contacts using `search_web` (do NOT open full browser tabs for discovery).

## Resolution Process

For each company name:
1. Call `search_web` with query: `"[Company Name]" careers OR jobs greenhouse OR lever OR ashby`.
2. Classify the URL and extract any ATS board token:
   - `"greenhouse"`: `boards.greenhouse.io/{board_token}` or `job-boards.greenhouse.io/{board_token}`
   - `"lever"`: `jobs.lever.co/{company_handle}`
   - `"ashby"`: `jobs.ashbyhq.com/{board_name}`
   - `"workday"`: `*.myworkdayjobs.com`
   - `"direct"`: company's own `careers.*` or `*/careers`
   - `"not_found"`: none found
3. Return structured JSON keyed by company name with `careers_url`, `type`, and `ats_token` (if Greenhouse/Lever/Ashby) so `SearchProfile.sources_config` can ingest it deterministically.
