# Fit Scoring & ATS Rating Criteria

Standard scoring used across all `proficiently-*` skills and the Gemini ATS evaluation engine (`backend/app/services/gemini_provider.py`).

## Evaluation Process

### 1. Check Dealbreakers First

Immediately classify as **Skip** (`recommendation = "skip"`) if ANY excluded keyword or dealbreaker from `SearchProfile` / `preferences.md` is present:
- Excluded keywords or company types (e.g., agency, crypto, defense, etc.)
- Incompatible location or onsite/hybrid constraint vs. candidate's `remote_preference`
- Mandatory travel or security clearance requirements not matched by candidate
- Compensation explicitly below minimum threshold

### 2. Evaluate ATS Keyword & Skills Alignment

Measure deterministic and semantic overlap between the job description and the candidate's CV:
- **ATS Keyword Score (0–100)**: Exact and close-variant coverage of critical hard skills, tools, frameworks, certifications, and role terminology found in the JD.
- **Skills Match Score (0–100)**: Coverage of must-have technical/functional capabilities vs. nice-to-have skills.
- **Experience Match Score (0–100)**: Alignment of years of experience, seniority level, domain scope, and leadership expectations.
- **ATS Readability Score (0–100)**: Clarity of resume structure (standard headings, contact details, concise bullet structure, quantified metrics, minimal formatting risk).

### 3. Score Must-Haves & Nice-to-Haves

Count how many must-have criteria from `SearchProfile` / `preferences.md` are met:
- All met → evaluate nice-to-haves (company stage, domain fit, growth potential, role scope)
- Most met → potential Medium / `apply` or `stretch` fit
- Few met → likely Low / `stretch` or `skip` fit

### 4. Assign Fit Tier & Recommendation

| Fit Tier | Recommendation | Overall Score | Criteria |
|----------|----------------|---------------|----------|
| **High** | `strong_apply` | 80–100 | No dealbreakers + all must-haves + strong ATS keyword/skills alignment |
| **Medium-High** | `apply` | 65–79 | No dealbreakers + most must-haves + solid core skills match with minor gaps |
| **Low-Medium** | `stretch` | 45–64 | No dealbreakers, noticeable skill/level gaps requiring tailored framing |
| **Skip** | `skip` | 0–44 | Dealbreaker present OR major mismatch on required role/stack/level |
