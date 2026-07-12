# ATS Navigation Patterns (Antigravity Browser Subagent)

Browser automation patterns for the three major Applicant Tracking Systems when delegating form-filling to Antigravity's `browser` subagent (`TypeName="browser"`).

## Greenhouse

- **Embedding**: Often embedded via cross-origin iframe (`id="grnhse_iframe"`) hosted at `job-boards.greenhouse.io` or `boards.greenhouse.io`.
- **URL pattern**:
  - Iframe src: `https://boards.greenhouse.io/embed/job_app?for={boardToken}&token={jobId}`
  - Direct form URL: `https://job-boards.greenhouse.io/embed/job_app?for={boardToken}&token={jobId}`
- **Workaround**: Instruct the `browser` subagent to inspect `document.getElementById('grnhse_iframe')?.src` and navigate directly to the `job-boards.greenhouse.io` / `boards.greenhouse.io` form URL so inputs render top-level.
- **Standard fields**: First Name*, Last Name*, Email*, Phone*, Resume/CV* (file upload), Cover Letter (file upload), Location (City)*, Country Code* (dropdown), LinkedIn Profile, How did you hear?* (dropdown), EEO disclosures, work authorization questions, privacy policy checkbox, Submit button.
- **Apply button text**: "Apply for this job".

---

## Lever

- **Embedding**: No iframe. Form renders natively on `jobs.lever.co`.
- **URL pattern**:
  - Job posting: `https://jobs.lever.co/{company}/{jobUUID}`
  - Application form: `https://jobs.lever.co/{company}/{jobUUID}/apply`
- **Standard fields**: Location*, Resume/CV* (file upload via "ATTACH RESUME/CV"), Full name*, Email*, Phone, Current location*, Current company, LinkedIn URL, GitHub URL, Portfolio URL, custom company-specific questions, Additional Information textarea (cover letter), EEO survey, Submit button.
- **Apply button text**: "APPLY FOR THIS JOB".

---

## Workday

- **Embedding**: No iframe. Redirects to `*.myworkdayjobs.com`.
- **URL pattern**: `https://{company}.wd{N}.myworkdayjobs.com/en-US/EXT/job/{location}/{title}_{jobId}/apply`
- **Landing options**: "Autofill with Resume", "Apply Manually", or "Use My Last Application".
- **Multi-step wizard** (after auth):
  1. My Information
  2. My Experience
  3. Application Questions
  4. Voluntary Disclosures
  5. Self Identify
  6. Review
- **Critical limitation**: Workday requires account sign-in/creation before the wizard begins. Never automate account creation or CAPTCHAs — ask the user to sign in manually in the browser and resume the existing `browser` subagent via `send_message`.
- **Navigation**: Scroll through each wizard page to surface off-viewport fields. Use "Save and Continue" validation feedback to catch any missed required fields.

---

## File Upload Staging in Antigravity

When instructing the `browser` subagent to upload a tailored resume or cover letter file, stage the file inside `<Artifact Directory Path>/browser_sandbox/uploads/<filename>` and pass the bare `<filename>` to the subagent for `setInputFiles`, OR prompt the user to attach the generated `.md`/exported PDF directly when an ATS blocks automated uploads.

## Human-in-the-Loop Submit Gate

**Never** instruct the `browser` subagent to click final Submit/Send on a live application without presenting the filled screenshot/summary and obtaining explicit confirmation from the user first.
