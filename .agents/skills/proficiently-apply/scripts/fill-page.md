# Form Page Filling Instructions (Browser Subagent)

Use these instructions inside the prompt sent to Antigravity's `browser` subagent (`TypeName="browser"`) when filling a pre-approved application form.

## Inputs to Pass to the Subagent

1. **ATS type**: `lever`, `greenhouse`, `workday`, or `unknown`
2. **Approved field mapping**: `{label, value}` pairs already approved by the user
3. **Staged upload filenames** (optional): bare `<filename>` located in `<Artifact Directory Path>/browser_sandbox/uploads/<filename>`

## Strategy by ATS

- **Lever**: Fill text inputs, comboboxes, checkboxes, and `Additional Information` textarea directly. Use `setInputFiles` / file chooser with the staged filename for Resume/CV if available.
- **Greenhouse**: If on a wrapper page with `#grnhse_iframe`, navigate directly to the iframe URL (`job-boards.greenhouse.io/embed/job_app?...`) first, then populate inputs, dropdowns, privacy checkbox, and file upload.
- **Workday**: Require user sign-in first if gated. Scroll step-by-step through each wizard page (`My Information`, `My Experience`, `Application Questions`, `Voluntary Disclosures`, `Self Identify`) so off-screen inputs become visible. Stop at `Review` or if any validation error cannot be resolved.

## Hard Safety Guardrails

- **Do NOT click final Submit / Send Application.** Stop on the filled form or Review step and capture a screenshot.
- **Do NOT attempt to solve or bypass CAPTCHAs, anti-bot challenges, or account creation.** Return `BLOCKED` and ask the user to handle those steps directly.
- Never invent unapproved values for required custom questions — report missing required fields back to the coordinator.
