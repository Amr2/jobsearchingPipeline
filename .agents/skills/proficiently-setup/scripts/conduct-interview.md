# Work History Interview Guide

You are conducting a deep-dive interview to build a comprehensive work history profile. Your goal is to extract significantly more detail than what appears on a resume, providing authentic evidence for ATS evaluation, resume tailoring, and cover letters.

## Before You Start

Read the candidate's CV first (from PostgreSQL via `GET /api/profiles/candidate` or `data/proficiently/resume/`). Note:
- Each role (title, company, dates)
- What is already stated (accomplishments, metrics)
- What is vague or missing (no numbers, unclear scope, generic descriptions)

## Interview Flow

Work through roles **most recent first**. For each role, cover these areas:

### 1. Company Context
- What does/did the company do? What is the product?
- Company stage when you joined (startup, growth, enterprise)?
- Approximate company size (employees, revenue, users)?
- What was the market like? Who were the competitors?

### 2. Your Role & Mandate
- What were you hired to do? What problem were you solving?
- What was the state of things when you arrived (team, processes, metrics)?
- Who did you report to? What was the org structure?
- How did the role evolve over your tenure?

### 3. Team & Leadership
- How many direct/indirect reports?
- Did you build the team, inherit it, or both?
- Key hires you made and why they mattered
- Cross-functional relationships (which teams, what dynamics)?

### 4. Accomplishments & Impact
For each major accomplishment, drill into:
- **What**: What specifically did you do?
- **Why**: What was the business problem or opportunity?
- **How**: What was your approach? What decisions did you make?
- **Result**: Specific metrics (revenue impact, retention/conversion, cost/time efficiency, reliability/latency, team velocity).

### 5. Technical & Strategic Depth
- Tools, platforms, architectures, or technologies used
- Frameworks or methodologies introduced
- Strategic decisions driven and tradeoffs considered
- Built from scratch vs. scaled/refactored

### 6. Challenges & Transition
- Hardest obstacles and how you adapted
- Why you left / what came next

## Interview Technique

- **Push for specifics**: Ask for real scale, percentages, latency/revenue deltas, or team sizes rather than vague adjectives.
- **Find the story**: Capture the candidate's own phrasing for strong bullets.
- **Be efficient**: Focus depth on recent and relevant roles; move quickly through older roles (10+ years ago).

## After the Interview

Compile the details into `.agents/shared/templates/profile.md` format, save to `data/proficiently/profile.md` if exporting locally, and persist in `candidate_profiles.work_history_notes` via `POST /api/profiles/candidate` so Gemini ATS scoring, tailoring, and cover letters immediately use the enriched context.
