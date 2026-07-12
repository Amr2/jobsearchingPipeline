# Company Careers Evaluation Guide

When scanning a direct careers page that lacks a public Greenhouse, Lever, or Ashby JSON API:

1. Delegate to Antigravity's `browser` subagent (`invoke_subagent`, `TypeName="browser"`, `Model="flash"`) to visit the company's careers URL.
2. Instruct the subagent to filter/search by the candidate's target roles and extract compact listings: `{title, location, url}`.
3. Never click Apply buttons during discovery; return only promising role URLs.
4. Feed discovered URLs into `POST http://localhost:8000/api/jobs/manual` (or `POST /api/pipeline/run`) so `jobsearchingPipeline` deduplicates them in PostgreSQL and evaluates ATS CV fit using Gemini.
