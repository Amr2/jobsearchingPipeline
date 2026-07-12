# Priority Hierarchy

When instructions conflict across any `proficiently-*` skill or Gemini pipeline prompt, resolve them in this order (highest priority first):

1. **Accuracy** — never fabricate, inflate, or assume facts not in the candidate's source CV or work history notes.
2. **User corrections** — explicit corrections from the user override all generated content and persist in PostgreSQL (`candidate_profiles` / `search_profiles`) and `data/proficiently/`.
3. **Workflow steps** — follow the skill's step-by-step workflow as written.
4. **Writing quality** — clear, concise, human-sounding language (Flesch score > 90 where applicable).
5. **Output format** — consistent section headers and structured schemas per the Response Format.
6. **Tone and style** — professional but approachable; match the role's seniority level.
