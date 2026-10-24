import { useEffect, useState } from "react";
import type { DragEvent } from "react";
import {
  AlertTriangle,
  ArrowRight,
  ChevronRight,
  FileText,
  Loader2,
  Play,
  Plus,
  Sparkles,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import { api } from "../api/client";
import type {
  CandidateProfile,
  ManualJobPaste,
  PipelineRun,
  SearchProfile,
} from "../types";
import { EmptyState, ToastStack, runStatusTone, scoreTone, titleCase, useToasts } from "./ui";

interface PipelineWorkbenchProps {
  candidate: CandidateProfile | null;
  searchProfile: SearchProfile | null;
  providerReady: boolean;
  activeProviderLabel: string;
  detectedProvidersCount: number;
  runs: PipelineRun[];
  activeRun: PipelineRun | null;
  onSelectActiveRun: (run: PipelineRun) => void;
  onRunStarted: (run: PipelineRun) => void;
  onCancelRun: () => void;
  onProfileChange: () => void;
  onOpenJobsTab: () => void;
  onInspectJob: (jobId: number) => void;
  onOpenProviders: () => void;
}

function splitTags(val: string): string[] {
  return val
    .split(/[\n,]/)
    .map((s) => s.trim())
    .filter(Boolean);
}

function formatWhen(iso: string | null | undefined): string {
  if (!iso) return "";
  const ts = Date.parse(iso);
  if (Number.isNaN(ts)) return "";
  return new Date(ts).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

const EMPTY_PASTE: ManualJobPaste = {
  title: "",
  company: "",
  location: "Remote",
  is_remote: true,
  salary_text: "",
  url: "",
  description_text: "",
};

const ACCEPTED_CV = ".pdf,.docx,.tex,.latex,.md,.markdown,.txt";

export function PipelineWorkbench({
  candidate,
  searchProfile,
  providerReady,
  activeProviderLabel,
  detectedProvidersCount,
  runs,
  activeRun,
  onSelectActiveRun,
  onRunStarted,
  onCancelRun,
  onProfileChange,
  onOpenJobsTab,
  onInspectJob,
  onOpenProviders,
}: PipelineWorkbenchProps) {
  // CV state
  const [cvText, setCvText] = useState("");
  const [latexSource, setLatexSource] = useState("");
  const [cvViewMode, setCvViewMode] = useState<"source" | "plain">("plain");
  const [workNotes, setWorkNotes] = useState("");
  const [cvSaving, setCvSaving] = useState(false);
  const [cvParsing, setCvParsing] = useState(false);
  const [dragging, setDragging] = useState(false);

  // Desired Job SearchProfile state
  const [targetRoles, setTargetRoles] = useState("Backend Engineer, Python Engineer");
  const [requiredSkills, setRequiredSkills] = useState("Python, FastAPI, PostgreSQL, Docker");
  const [preferredSkills, setPreferredSkills] = useState("TypeScript, React, Kubernetes");
  const [locations, setLocations] = useState("");
  const [remotePref, setRemotePref] = useState<"any" | "remote" | "hybrid" | "onsite">("any");
  const [excludedKeywords, setExcludedKeywords] = useState("crypto, web3");
  const [maxJobs, setMaxJobs] = useState(10);

  // Multi-platform sources
  const [useLinkedin, setUseLinkedin] = useState(true);
  const [useIndeed, setUseIndeed] = useState(true);
  const [useGlassdoor, setUseGlassdoor] = useState(false);
  const [useZipRecruiter, setUseZipRecruiter] = useState(false);
  const [useGoogleJobs, setUseGoogleJobs] = useState(false);
  const [useBayt, setUseBayt] = useState(false);
  const [countryIndeed, setCountryIndeed] = useState("USA");
  const [hoursOld, setHoursOld] = useState(168);

  const [useRemotive, setUseRemotive] = useState(true);
  const [useArbeitnow, setUseArbeitnow] = useState(true);
  const [useRemoteOK, setUseRemoteOK] = useState(true);
  const [useHimalayas, setUseHimalayas] = useState(true);
  const [useJobicy, setUseJobicy] = useState(true);
  const [useWWR, setUseWWR] = useState(true);
  const [useTheMuse, setUseTheMuse] = useState(false);

  const [greenhouseBoards, setGreenhouseBoards] = useState("");
  const [leverCompanies, setLeverCompanies] = useState("");
  const [ashbyBoards, setAshbyBoards] = useState("");
  const [smartRecruitersCompanies, setSmartRecruitersCompanies] = useState("");

  // Matching strictness & concurrency
  const [matchStrictness, setMatchStrictness] = useState<"strict" | "balanced">("strict");
  const [includeCachedDb, setIncludeCachedDb] = useState(true);
  const [concurrency, setConcurrency] = useState(3);
  const [spSaving, setSpSaving] = useState(false);

  // Manual wanted jobs state
  const [manualUrlsText, setManualUrlsText] = useState("");
  const [pastedJobs, setPastedJobs] = useState<ManualJobPaste[]>([]);
  const [showPasteForm, setShowPasteForm] = useState(false);
  const [pasteDraft, setPasteDraft] = useState<ManualJobPaste>(EMPTY_PASTE);

  const [triggering, setTriggering] = useState(false);
  const { toasts, push, dismiss } = useToasts();

  useEffect(() => {
    if (candidate) {
      setCvText(candidate.raw_cv_text || "");
      setLatexSource(candidate.raw_cv_source || "");
      setCvViewMode(candidate.cv_format === "latex" && candidate.raw_cv_source ? "source" : "plain");
      setWorkNotes(candidate.work_history_notes || "");
    }
  }, [candidate]);

  useEffect(() => {
    if (searchProfile) {
      setTargetRoles((searchProfile.target_roles || []).join(", "));
      setRequiredSkills((searchProfile.required_skills || []).join(", "));
      setPreferredSkills((searchProfile.preferred_skills || []).join(", "));
      setLocations((searchProfile.locations || []).join(", "));
      setRemotePref(searchProfile.remote_preference || "any");
      setExcludedKeywords((searchProfile.excluded_keywords || []).join(", "));
      setMaxJobs(searchProfile.max_jobs_to_evaluate || 10);

      const src = searchProfile.sources_config || ({} as SearchProfile["sources_config"]);
      setUseLinkedin(src.linkedin ?? true);
      setUseIndeed(src.indeed ?? true);
      setUseGlassdoor(src.glassdoor ?? false);
      setUseZipRecruiter(src.zip_recruiter ?? false);
      setUseGoogleJobs(src.google_jobs ?? false);
      setUseBayt(src.bayt ?? false);
      setCountryIndeed(src.country_indeed || "USA");
      setHoursOld(src.hours_old || 168);

      setUseRemotive(src.remotive ?? true);
      setUseArbeitnow(src.arbeitnow ?? true);
      setUseRemoteOK(src.remoteok ?? true);
      setUseHimalayas(src.himalayas ?? true);
      setUseJobicy(src.jobicy ?? true);
      setUseWWR(src.weworkremotely ?? true);
      setUseTheMuse(src.themuse ?? false);

      setGreenhouseBoards((src.greenhouse_boards || []).join(", "));
      setLeverCompanies((src.lever_companies || []).join(", "));
      setAshbyBoards((src.ashby_boards || []).join(", "));
      setSmartRecruitersCompanies((src.smartrecruiters_companies || []).join(", "));

      setMatchStrictness(src.match_strictness || "strict");
      setIncludeCachedDb(src.include_cached_db_jobs ?? true);
      setConcurrency(src.concurrency || 3);
    }
  }, [searchProfile]);

  function errText(err: unknown) {
    return err instanceof Error ? err.message : String(err);
  }

  async function handleFileUpload(file: File) {
    setCvSaving(true);
    try {
      const saved = await api.uploadCandidateCV(file, workNotes);
      setCvText(saved.raw_cv_text);
      setLatexSource(saved.raw_cv_source || "");
      setCvViewMode(saved.cv_format === "latex" && saved.raw_cv_source ? "source" : "plain");
      push("success", `Resume uploaded from ${file.name}.`);
      onProfileChange();
    } catch (err) {
      push("error", errText(err));
    } finally {
      setCvSaving(false);
    }
  }

  function handleDrop(e: DragEvent<HTMLLabelElement>) {
    e.preventDefault();
    setDragging(false);
    const f = e.dataTransfer.files?.[0];
    if (f && !cvSaving) handleFileUpload(f);
  }

  function currentCvPayload() {
    const isViewingLatex = cvViewMode === "source" && Boolean(latexSource.trim());
    const effectiveRaw = isViewingLatex ? latexSource : cvText;
    return {
      raw_cv_text: effectiveRaw,
      cv_format: isViewingLatex ? "latex" : null,
      raw_cv_source: isViewingLatex
        ? latexSource
        : candidate?.cv_format === "latex"
          ? latexSource || null
          : null,
      work_history_notes: workNotes || null,
    };
  }

  async function handleSaveCV() {
    const payload = currentCvPayload();
    if (payload.raw_cv_text.trim().length < 10) {
      push("error", "Add your resume first — upload a file or paste the text.");
      return;
    }
    setCvSaving(true);
    try {
      const saved = await api.saveCandidateProfile(payload);
      setCvText(saved.raw_cv_text);
      setLatexSource(saved.raw_cv_source || "");
      push("success", "Resume saved.");
      onProfileChange();
    } catch (err) {
      push("error", errText(err));
    } finally {
      setCvSaving(false);
    }
  }

  async function handleParseCVWithLLM() {
    if (!candidate) return;
    setCvParsing(true);
    try {
      await api.parseCandidateCV(candidate.id);
      push("success", `Resume parsed with ${activeProviderLabel}.`);
      onProfileChange();
    } catch (err) {
      push("error", errText(err));
    } finally {
      setCvParsing(false);
    }
  }

  async function saveSearchPrefs(candId: number) {
    return api.saveSearchProfile({
      candidate_profile_id: candId,
      name: "Default Job Search",
      target_roles: splitTags(targetRoles),
      required_skills: splitTags(requiredSkills),
      preferred_skills: splitTags(preferredSkills),
      locations: splitTags(locations),
      remote_preference: remotePref,
      excluded_keywords: splitTags(excludedKeywords),
      min_salary: null,
      max_jobs_to_evaluate: Math.max(1, Math.min(30, Number(maxJobs) || 10)),
      sources_config: {
        linkedin: useLinkedin,
        indeed: useIndeed,
        glassdoor: useGlassdoor,
        zip_recruiter: useZipRecruiter,
        google_jobs: useGoogleJobs,
        bayt: useBayt,
        country_indeed: countryIndeed,
        hours_old: hoursOld,
        remotive: useRemotive,
        arbeitnow: useArbeitnow,
        remoteok: useRemoteOK,
        himalayas: useHimalayas,
        jobicy: useJobicy,
        weworkremotely: useWWR,
        themuse: useTheMuse,
        greenhouse_boards: splitTags(greenhouseBoards),
        lever_companies: splitTags(leverCompanies),
        ashby_boards: splitTags(ashbyBoards),
        smartrecruiters_companies: splitTags(smartRecruitersCompanies),
        match_strictness: matchStrictness,
        include_cached_db_jobs: includeCachedDb,
        concurrency: Math.max(1, Math.min(6, Number(concurrency) || 3)),
      },
    });
  }

  async function handleSaveSearchProfile() {
    setSpSaving(true);
    try {
      let candId = candidate?.id;
      if (!candId) {
        const cvPayload = currentCvPayload();
        if (cvPayload.raw_cv_text.trim().length < 10) {
          throw new Error("Add your resume before saving search preferences.");
        }
        const savedCand = await api.saveCandidateProfile(cvPayload);
        candId = savedCand.id;
      }
      await saveSearchPrefs(candId);
      push("success", "Search preferences saved.");
      onProfileChange();
    } catch (err) {
      push("error", errText(err));
    } finally {
      setSpSaving(false);
    }
  }

  function handleAddPastedJob() {
    if (
      !pasteDraft.title.trim() ||
      !pasteDraft.company.trim() ||
      pasteDraft.description_text.trim().length < 20
    ) {
      push("error", "A job needs a title, company and a description of at least 20 characters.");
      return;
    }
    setPastedJobs((prev) => [...prev, { ...pasteDraft }]);
    setPasteDraft(EMPTY_PASTE);
    setShowPasteForm(false);
  }

  async function handleRunPipelineManually() {
    setTriggering(true);
    try {
      const cvPayload = currentCvPayload();
      if (cvPayload.raw_cv_text.trim().length < 10) {
        throw new Error("Add your resume before running the pipeline.");
      }
      const savedCand = await api.saveCandidateProfile(cvPayload);
      const savedSp = await saveSearchPrefs(savedCand.id);
      const manualUrls = splitTags(manualUrlsText);

      const run = await api.triggerPipelineRun({
        candidate_profile_id: savedCand.id,
        search_profile_id: savedSp.id,
        manual_urls: manualUrls,
        manual_jobs: pastedJobs,
        extra_keywords: [],
        max_jobs_to_evaluate: Math.max(1, Math.min(30, Number(maxJobs) || 10)),
        concurrency: Math.max(1, Math.min(6, Number(concurrency) || 3)),
        include_cached_db_jobs: includeCachedDb,
      });
      onRunStarted(run);
      onProfileChange();
    } catch (err) {
      push("error", errText(err));
    } finally {
      setTriggering(false);
    }
  }

  const parsedSkills = candidate?.parsed_cv_json?.skills || [];
  const sourceEntries = Object.entries(activeRun?.stats.source_counts || {}).sort(
    (a, b) => b[1] - a[1]
  );
  const recentEvaluated = activeRun?.stats.recent_evaluated || [];
  const runLive = Boolean(activeRun && ["pending", "running"].includes(activeRun.status));
  const runMatched = activeRun?.stats.matched ?? activeRun?.stats.selected_for_ats ?? 0;
  const runRated = activeRun?.stats.evaluated ?? 0;
  const runPct = runMatched > 0 ? Math.min(100, Math.round((runRated / runMatched) * 100)) : 0;
  const isLatex = candidate?.cv_format === "latex" || Boolean(latexSource);
  const showingLatex = cvViewMode === "source" && Boolean(latexSource);

  const enabledSources = [
    useLinkedin,
    useIndeed,
    useGlassdoor,
    useGoogleJobs,
    useZipRecruiter,
    useBayt,
    useRemotive,
    useArbeitnow,
    useRemoteOK,
    useHimalayas,
    useJobicy,
    useWWR,
    useTheMuse,
  ].filter(Boolean).length;
  const companyBoards =
    splitTags(greenhouseBoards).length +
    splitTags(leverCompanies).length +
    splitTags(ashbyBoards).length +
    splitTags(smartRecruitersCompanies).length;

  const chip = (label: string, checked: boolean, set: (v: boolean) => void) => (
    <label className="checkbox-chip">
      <input type="checkbox" checked={checked} onChange={(e) => set(e.target.checked)} />
      {label}
    </label>
  );

  return (
    <>
      <header className="page-header">
        <div>
          <h1 className="page-title">Pipeline</h1>
          <p className="page-subtitle">
            Your resume and search criteria drive every run. Changes are saved when you run.
          </p>
        </div>
      </header>

      {!providerReady && (
        <div className="banner banner-warn">
          <AlertTriangle size={15} />
          <div className="banner-body">
            <strong>No AI provider connected.</strong>{" "}
            <span className="muted">
              {detectedProvidersCount > 0
                ? `${detectedProvidersCount} found on this machine. Jobs will still be fetched, but not rated.`
                : "Jobs will still be fetched, but rating and tailoring need a provider."}
            </span>
          </div>
          <button type="button" className="btn btn-sm" onClick={onOpenProviders}>
            Connect
          </button>
        </div>
      )}

      <div className="workbench">
        {/* ---------------- Left column: setup ---------------- */}
        <div className="stack">
          {/* Resume */}
          <section className="card">
            <div className="card-header">
              <div>
                <h2 className="card-title">
                  <FileText size={16} />
                  Resume
                </h2>
                <p className="card-desc">
                  {candidate
                    ? candidate.source_filename
                      ? `Saved from ${candidate.source_filename}`
                      : "Saved"
                    : "Not saved yet"}
                </p>
              </div>
              {candidate && (
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={handleParseCVWithLLM}
                  disabled={cvParsing || !providerReady}
                  title={providerReady ? `Extract skills with ${activeProviderLabel}` : "Connect an AI provider first"}
                >
                  {cvParsing ? <Loader2 size={14} className="spin" /> : <Sparkles size={14} />}
                  {cvParsing ? "Parsing…" : "Parse with AI"}
                </button>
              )}
            </div>

            <div className="card-body">
              <label
                className={`upload-drop ${dragging ? "dragging" : ""}`}
                style={{ marginBottom: 16 }}
                onDragOver={(e) => {
                  e.preventDefault();
                  setDragging(true);
                }}
                onDragLeave={() => setDragging(false)}
                onDrop={handleDrop}
              >
                {cvSaving ? <Loader2 size={18} className="spin" /> : <Upload size={18} />}
                <span>
                  {cvSaving ? (
                    "Uploading…"
                  ) : (
                    <>
                      <strong style={{ fontWeight: 500 }}>Upload a file</strong>{" "}
                      <span className="subtle">or drop it here — PDF, DOCX, TEX, MD or TXT</span>
                    </>
                  )}
                </span>
                <input
                  type="file"
                  accept={ACCEPTED_CV}
                  disabled={cvSaving}
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (f) handleFileUpload(f);
                    e.target.value = "";
                  }}
                />
              </label>

              <div className="field">
                <div className="row row-between">
                  <label htmlFor="cv-textarea" className="field-label">
                    {showingLatex ? "LaTeX source" : "Resume text"}
                  </label>
                  {isLatex && (
                    <div className="segmented" role="tablist" aria-label="Resume view">
                      <button
                        type="button"
                        className={cvViewMode === "source" ? "active" : ""}
                        onClick={() => setCvViewMode("source")}
                      >
                        LaTeX
                      </button>
                      <button
                        type="button"
                        className={cvViewMode === "plain" ? "active" : ""}
                        onClick={() => setCvViewMode("plain")}
                      >
                        Plain text
                      </button>
                    </div>
                  )}
                </div>
                <textarea
                  id="cv-textarea"
                  className="textarea mono"
                  style={{ minHeight: 240 }}
                  placeholder="Paste your resume here, or upload a file above."
                  value={showingLatex ? latexSource : cvText}
                  onChange={(e) => {
                    if (showingLatex) {
                      setLatexSource(e.target.value);
                    } else {
                      setCvText(e.target.value);
                    }
                  }}
                />
              </div>

              <div className="field">
                <label htmlFor="work-notes-textarea">Additional context</label>
                <textarea
                  id="work-notes-textarea"
                  className="textarea"
                  style={{ minHeight: 76 }}
                  placeholder="Achievements, metrics or details that aren't on your resume."
                  value={workNotes}
                  onChange={(e) => setWorkNotes(e.target.value)}
                />
                <span className="field-hint">Used as extra facts when tailoring. Never invented.</span>
              </div>

              {parsedSkills.length > 0 && (
                <div style={{ marginTop: 18 }}>
                  <p className="section-label">Extracted skills · {parsedSkills.length}</p>
                  <div className="tag-list">
                    {parsedSkills.slice(0, 30).map((sk) => (
                      <span key={sk} className="tag">
                        {sk}
                      </span>
                    ))}
                    {parsedSkills.length > 30 && (
                      <span className="tag subtle">+{parsedSkills.length - 30}</span>
                    )}
                  </div>
                </div>
              )}
            </div>

            <div className="card-footer">
              <span className="subtle small">
                {isLatex ? "LaTeX detected — tailored resumes can be exported as .tex" : ""}
              </span>
              <button type="button" className="btn" onClick={handleSaveCV} disabled={cvSaving}>
                {cvSaving ? "Saving…" : "Save resume"}
              </button>
            </div>
          </section>

          {/* Search criteria */}
          <section className="card">
            <div className="card-header">
              <div>
                <h2 className="card-title">Search criteria</h2>
                <p className="card-desc">Separate multiple values with commas.</p>
              </div>
            </div>

            <div className="card-body">
              <div className="grid-2-tight">
                <div className="field">
                  <label htmlFor="target-roles">Target roles</label>
                  <input
                    id="target-roles"
                    className="input"
                    value={targetRoles}
                    onChange={(e) => setTargetRoles(e.target.value)}
                    placeholder="Backend Engineer, Python Engineer"
                  />
                </div>
                <div className="field">
                  <label htmlFor="remote-pref">Work mode</label>
                  <select
                    id="remote-pref"
                    className="select"
                    value={remotePref}
                    onChange={(e) => setRemotePref(e.target.value as typeof remotePref)}
                  >
                    <option value="any">Any</option>
                    <option value="remote">Remote only</option>
                    <option value="hybrid">Hybrid</option>
                    <option value="onsite">On-site</option>
                  </select>
                </div>
              </div>

              <div className="field">
                <label htmlFor="req-skills">Must-have skills</label>
                <input
                  id="req-skills"
                  className="input"
                  value={requiredSkills}
                  onChange={(e) => setRequiredSkills(e.target.value)}
                  placeholder="Python, FastAPI, PostgreSQL"
                />
              </div>

              <div className="grid-2-tight">
                <div className="field">
                  <label htmlFor="pref-skills">Nice-to-have skills</label>
                  <input
                    id="pref-skills"
                    className="input"
                    value={preferredSkills}
                    onChange={(e) => setPreferredSkills(e.target.value)}
                    placeholder="TypeScript, React"
                  />
                </div>
                <div className="field">
                  <label htmlFor="excluded-kw">Exclude keywords</label>
                  <input
                    id="excluded-kw"
                    className="input"
                    value={excludedKeywords}
                    onChange={(e) => setExcludedKeywords(e.target.value)}
                    placeholder="crypto, agency"
                  />
                </div>
              </div>

              <div className="field">
                <label htmlFor="locations-input">Locations</label>
                <input
                  id="locations-input"
                  className="input"
                  value={locations}
                  onChange={(e) => setLocations(e.target.value)}
                  placeholder="Leave empty to search everywhere"
                />
              </div>
            </div>

            <div className="card-footer">
              <span />
              <button
                type="button"
                className="btn"
                onClick={handleSaveSearchProfile}
                disabled={spSaving}
              >
                {spSaving ? "Saving…" : "Save criteria"}
              </button>
            </div>
          </section>

          {/* Sources */}
          <details className="card">
            <summary className="card-header">
              <div>
                <h2 className="card-title">
                  <ChevronRight size={15} className="chev" />
                  Sources
                </h2>
                <p className="card-desc" style={{ marginLeft: 23 }}>
                  {enabledSources} boards enabled
                  {companyBoards > 0 ? ` · ${companyBoards} company pages` : ""}
                </p>
              </div>
            </summary>

            <div className="card-body">
              <div className="subsection">
                <p className="section-label">Job boards</p>
                <div className="checkbox-row" style={{ marginBottom: 12 }}>
                  {chip("LinkedIn", useLinkedin, setUseLinkedin)}
                  {chip("Indeed", useIndeed, setUseIndeed)}
                  {chip("Glassdoor", useGlassdoor, setUseGlassdoor)}
                  {chip("Google Jobs", useGoogleJobs, setUseGoogleJobs)}
                  {chip("ZipRecruiter", useZipRecruiter, setUseZipRecruiter)}
                  {chip("Bayt", useBayt, setUseBayt)}
                </div>
                <div className="grid-2-tight">
                  <div className="field">
                    <label htmlFor="country-select">Country (Indeed, Glassdoor)</label>
                    <select
                      id="country-select"
                      className="select"
                      value={countryIndeed}
                      onChange={(e) => setCountryIndeed(e.target.value)}
                    >
                      <option value="USA">United States</option>
                      <option value="UK">United Kingdom</option>
                      <option value="Egypt">Egypt</option>
                      <option value="Germany">Germany</option>
                      <option value="Canada">Canada</option>
                      <option value="United Arab Emirates">United Arab Emirates</option>
                      <option value="France">France</option>
                      <option value="Netherlands">Netherlands</option>
                      <option value="India">India</option>
                      <option value="Australia">Australia</option>
                    </select>
                  </div>
                  <div className="field">
                    <label htmlFor="hours-old-select">Posted within</label>
                    <select
                      id="hours-old-select"
                      className="select"
                      value={hoursOld}
                      onChange={(e) => setHoursOld(Number(e.target.value))}
                    >
                      <option value={24}>24 hours</option>
                      <option value={72}>3 days</option>
                      <option value={168}>7 days</option>
                      <option value={336}>14 days</option>
                    </select>
                  </div>
                </div>
              </div>

              <div className="subsection">
                <p className="section-label">Remote job feeds</p>
                <div className="checkbox-row">
                  {chip("Remotive", useRemotive, setUseRemotive)}
                  {chip("Arbeitnow", useArbeitnow, setUseArbeitnow)}
                  {chip("RemoteOK", useRemoteOK, setUseRemoteOK)}
                  {chip("Himalayas", useHimalayas, setUseHimalayas)}
                  {chip("Jobicy", useJobicy, setUseJobicy)}
                  {chip("We Work Remotely", useWWR, setUseWWR)}
                  {chip("The Muse", useTheMuse, setUseTheMuse)}
                </div>
              </div>

              <div className="subsection">
                <p className="section-label">Company career pages</p>
                <div className="grid-2-tight">
                  <div className="field">
                    <label htmlFor="gh-boards">Greenhouse</label>
                    <input
                      id="gh-boards"
                      className="input"
                      value={greenhouseBoards}
                      onChange={(e) => setGreenhouseBoards(e.target.value)}
                      placeholder="stripe, cloudflare"
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="lever-boards">Lever</label>
                    <input
                      id="lever-boards"
                      className="input"
                      value={leverCompanies}
                      onChange={(e) => setLeverCompanies(e.target.value)}
                      placeholder="netflix"
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="ashby-boards">Ashby</label>
                    <input
                      id="ashby-boards"
                      className="input"
                      value={ashbyBoards}
                      onChange={(e) => setAshbyBoards(e.target.value)}
                      placeholder="linear"
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="sr-boards">SmartRecruiters</label>
                    <input
                      id="sr-boards"
                      className="input"
                      value={smartRecruitersCompanies}
                      onChange={(e) => setSmartRecruitersCompanies(e.target.value)}
                      placeholder="visa, bosch"
                    />
                  </div>
                </div>
                <span className="field-hint">Use the company handle from its careers URL.</span>
              </div>
            </div>

            <div className="card-footer">
              <span />
              <button
                type="button"
                className="btn"
                onClick={handleSaveSearchProfile}
                disabled={spSaving}
              >
                {spSaving ? "Saving…" : "Save sources"}
              </button>
            </div>
          </details>
        </div>

        {/* ---------------- Right column: run ---------------- */}
        <div className="workbench-aside">
          <section className="card">
            <div className="card-header">
              <h2 className="card-title">New run</h2>
            </div>

            <div className="card-body">
              <div className="grid-2-tight">
                <div className="field">
                  <label htmlFor="max-jobs-input">Jobs to rate</label>
                  <input
                    id="max-jobs-input"
                    type="number"
                    min={1}
                    max={30}
                    className="input tabular"
                    value={maxJobs}
                    onChange={(e) => setMaxJobs(Number(e.target.value))}
                  />
                </div>
                <div className="field">
                  <label htmlFor="concurrency-select">Parallel ratings</label>
                  <select
                    id="concurrency-select"
                    className="select"
                    value={concurrency}
                    onChange={(e) => setConcurrency(Number(e.target.value))}
                  >
                    <option value={1}>1</option>
                    <option value={2}>2</option>
                    <option value={3}>3</option>
                    <option value={4}>4</option>
                    <option value={6}>6</option>
                  </select>
                </div>
              </div>

              <div className="field">
                <span className="field-label">Matching</span>
                <div className="segmented" style={{ alignSelf: "flex-start" }}>
                  <button
                    type="button"
                    className={matchStrictness === "strict" ? "active" : ""}
                    onClick={() => setMatchStrictness("strict")}
                  >
                    Strict
                  </button>
                  <button
                    type="button"
                    className={matchStrictness === "balanced" ? "active" : ""}
                    onClick={() => setMatchStrictness("balanced")}
                  >
                    Balanced
                  </button>
                </div>
                <span className="field-hint">
                  {matchStrictness === "strict"
                    ? "Only jobs that closely fit your roles and must-have skills."
                    : "Also include adjacent roles and partial skill matches."}
                </span>
              </div>

              <label className="check-row">
                <input
                  type="checkbox"
                  checked={includeCachedDb}
                  onChange={(e) => setIncludeCachedDb(e.target.checked)}
                />
                Include jobs from earlier runs
              </label>

              <hr className="divider" />

              <div className="field">
                <label htmlFor="manual-urls">Specific job links</label>
                <textarea
                  id="manual-urls"
                  className="textarea"
                  style={{ minHeight: 64 }}
                  placeholder="One URL per line (optional)"
                  value={manualUrlsText}
                  onChange={(e) => setManualUrlsText(e.target.value)}
                />
              </div>

              {pastedJobs.length > 0 && (
                <div className="list" style={{ marginBottom: 10 }}>
                  {pastedJobs.map((pj, idx) => (
                    <div key={`${pj.title}-${idx}`} className="list-item">
                      <div className="list-item-main">
                        <div className="list-item-title truncate">{pj.title}</div>
                        <div className="list-item-sub truncate">
                          {pj.company}
                          {pj.location ? ` · ${pj.location}` : ""}
                        </div>
                      </div>
                      <button
                        type="button"
                        className="btn btn-sm btn-ghost btn-icon btn-danger"
                        onClick={() => setPastedJobs((prev) => prev.filter((_, i) => i !== idx))}
                        aria-label={`Remove ${pj.title}`}
                      >
                        <Trash2 size={13} />
                      </button>
                    </div>
                  ))}
                </div>
              )}

              {showPasteForm ? (
                <div className="stack-sm" style={{ padding: 12, border: "1px solid var(--border)", borderRadius: "var(--radius)" }}>
                  <div className="row row-between">
                    <span className="field-label">Paste a job description</span>
                    <button
                      type="button"
                      className="btn btn-sm btn-ghost btn-icon"
                      onClick={() => setShowPasteForm(false)}
                      aria-label="Close"
                    >
                      <X size={14} />
                    </button>
                  </div>
                  <input
                    className="input"
                    placeholder="Job title"
                    value={pasteDraft.title}
                    onChange={(e) => setPasteDraft({ ...pasteDraft, title: e.target.value })}
                  />
                  <div className="input-group">
                    <input
                      className="input"
                      placeholder="Company"
                      value={pasteDraft.company}
                      onChange={(e) => setPasteDraft({ ...pasteDraft, company: e.target.value })}
                    />
                    <input
                      className="input"
                      placeholder="Location"
                      value={pasteDraft.location}
                      onChange={(e) => setPasteDraft({ ...pasteDraft, location: e.target.value })}
                    />
                  </div>
                  <input
                    className="input"
                    placeholder="Job URL (optional)"
                    value={pasteDraft.url}
                    onChange={(e) => setPasteDraft({ ...pasteDraft, url: e.target.value })}
                  />
                  <textarea
                    className="textarea"
                    style={{ minHeight: 100 }}
                    placeholder="Full job description"
                    value={pasteDraft.description_text}
                    onChange={(e) =>
                      setPasteDraft({ ...pasteDraft, description_text: e.target.value })
                    }
                  />
                  <div className="row row-between">
                    <label className="check-row">
                      <input
                        type="checkbox"
                        checked={pasteDraft.is_remote}
                        onChange={(e) => setPasteDraft({ ...pasteDraft, is_remote: e.target.checked })}
                      />
                      Remote
                    </label>
                    <button type="button" className="btn btn-sm" onClick={handleAddPastedJob}>
                      Add job
                    </button>
                  </div>
                </div>
              ) : (
                <button
                  type="button"
                  className="btn btn-sm btn-ghost"
                  style={{ marginLeft: -10 }}
                  onClick={() => setShowPasteForm(true)}
                >
                  <Plus size={14} />
                  Paste a job description
                </button>
              )}
            </div>

            <div className="card-footer">
              <button
                type="button"
                className="btn btn-primary btn-lg btn-block"
                onClick={handleRunPipelineManually}
                disabled={triggering || runLive}
              >
                {triggering || runLive ? (
                  <Loader2 size={16} className="spin" />
                ) : (
                  <Play size={15} fill="currentColor" />
                )}
                {triggering ? "Starting…" : runLive ? "Run in progress" : "Run pipeline"}
              </button>
            </div>
          </section>

          {/* Latest run */}
          {activeRun ? (
            <section className="card">
              <div className="card-header">
                <div>
                  <h2 className="card-title">
                    Run #{activeRun.id}
                    <span className={`pill pill-${runStatusTone(activeRun.status)}`}>
                      {titleCase(activeRun.status)}
                    </span>
                  </h2>
                  <p className="card-desc">{formatWhen(activeRun.started_at)}</p>
                </div>
                {runLive ? (
                  <button type="button" className="btn btn-sm" onClick={onCancelRun}>
                    Cancel
                  </button>
                ) : (
                  <button type="button" className="btn btn-sm" onClick={onOpenJobsTab}>
                    View jobs
                    <ArrowRight size={13} />
                  </button>
                )}
              </div>

              <div className="card-body stack">
                {runLive && (
                  <div>
                    <div className="row row-between small" style={{ marginBottom: 6 }}>
                      <span className="muted cap">{activeRun.current_stage || "Starting"}</span>
                      <span className="subtle tabular">
                        {runMatched > 0 ? `${runRated} / ${runMatched} rated` : ""}
                      </span>
                    </div>
                    <div className="bar-track">
                      <div
                        className={`bar-fill ${runMatched > 0 ? "" : "indeterminate"}`}
                        style={{ width: `${Math.max(4, runPct)}%` }}
                      />
                    </div>
                  </div>
                )}

                <div className="stat-grid">
                  <div className="stat">
                    <div className="stat-value">{activeRun.stats.fetched ?? 0}</div>
                    <div className="stat-label">Fetched</div>
                  </div>
                  <div className="stat">
                    <div className="stat-value">{activeRun.stats.deduped_new ?? 0}</div>
                    <div className="stat-label">New</div>
                  </div>
                  <div className="stat">
                    <div className="stat-value">{activeRun.stats.deduped_existing ?? 0}</div>
                    <div className="stat-label">Seen before</div>
                  </div>
                  <div className="stat">
                    <div className="stat-value">{runMatched}</div>
                    <div className="stat-label">Matched</div>
                  </div>
                  <div className="stat">
                    <div className="stat-value">{activeRun.stats.prefiltered_out ?? 0}</div>
                    <div className="stat-label">Filtered out</div>
                  </div>
                  <div className="stat">
                    <div className="stat-value">{runRated}</div>
                    <div className="stat-label">Rated</div>
                  </div>
                </div>

                {activeRun.status.startsWith("completed") && runMatched === 0 && (
                  <div className="banner banner-warn" style={{ marginBottom: 0 }}>
                    <AlertTriangle size={15} />
                    <div className="banner-body">
                      No jobs matched this time. Fetched jobs are kept in the Archive on the Jobs
                      page — try Balanced matching or broader roles.
                    </div>
                  </div>
                )}

                {recentEvaluated.length > 0 && (
                  <div>
                    <p className="section-label">Latest ratings</p>
                    <div className="list">
                      {recentEvaluated.map((item) => (
                        <button
                          key={item.job_id}
                          type="button"
                          className="list-item"
                          onClick={() => onInspectJob(item.job_id)}
                        >
                          <div className="list-item-main">
                            <div className="list-item-title truncate">{item.title}</div>
                            <div className="list-item-sub truncate">{item.company}</div>
                          </div>
                          <span className={`score-badge pill-${scoreTone(item.overall_score)}`}>
                            {Math.round(item.overall_score)}
                          </span>
                        </button>
                      ))}
                    </div>
                  </div>
                )}

                {sourceEntries.length > 0 && (
                  <div>
                    <p className="section-label">By source</p>
                    <div className="tag-list">
                      {sourceEntries.map(([src, count]) => (
                        <span key={src} className="tag">
                          {src}
                          <span className="subtle tabular" style={{ marginLeft: 6 }}>
                            {count}
                          </span>
                        </span>
                      ))}
                    </div>
                  </div>
                )}

                {(activeRun.stage_logs || []).length > 0 && (
                  <div>
                    <p className="section-label">Activity</p>
                    <div className="timeline">
                      {(activeRun.stage_logs || []).map((log, i) => {
                        const tone =
                          log.status === "done"
                            ? "dot-green"
                            : log.status === "error"
                              ? "dot-red"
                              : log.status === "warning"
                                ? "dot-amber"
                                : "dot-blue dot-pulse";
                        return (
                          <div key={`${log.stage}-${i}`} className="timeline-item">
                            <span className={`dot ${tone}`} />
                            <div>
                              <div className="timeline-stage">{log.stage}</div>
                              <div className="timeline-detail">{log.detail}</div>
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                )}

                {(activeRun.stats.errors || []).length > 0 && (
                  <div className="banner banner-warn" style={{ marginBottom: 0 }}>
                    <AlertTriangle size={15} />
                    <div className="banner-body">
                      <strong>Notices</strong>
                      <ul style={{ marginTop: 4 }}>
                        {(activeRun.stats.errors || []).map((e, idx) => (
                          <li key={idx} className="muted">
                            {e}
                          </li>
                        ))}
                      </ul>
                    </div>
                  </div>
                )}
              </div>

              {runs.length > 1 && (
                <div className="card-footer">
                  <label htmlFor="run-history" className="subtle small">
                    History
                  </label>
                  <select
                    id="run-history"
                    className="select select-sm"
                    style={{ width: "auto", maxWidth: 240 }}
                    value={activeRun.id}
                    onChange={(e) => {
                      const r = runs.find((x) => x.id === Number(e.target.value));
                      if (r) onSelectActiveRun(r);
                    }}
                  >
                    {runs.slice(0, 12).map((r) => (
                      <option key={r.id} value={r.id}>
                        #{r.id} · {titleCase(r.status)} · {formatWhen(r.started_at)}
                      </option>
                    ))}
                  </select>
                </div>
              )}
            </section>
          ) : (
            <section className="card">
              <EmptyState icon={<Play size={20} />} title="No runs yet">
                Add your resume and criteria, then run the pipeline to fetch and rate jobs.
              </EmptyState>
            </section>
          )}
        </div>
      </div>

      <ToastStack toasts={toasts} onDismiss={dismiss} />
    </>
  );
}
