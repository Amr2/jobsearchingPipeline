import type { ReactNode } from "react";
import { Search, Users, X } from "lucide-react";
import type { ATSEvaluation, ApplicationStatus, JobMetaSummary } from "../../types";
import type { ColumnDef } from "./types";

export const STATUS_OPTIONS: ApplicationStatus[] = [
  "discovered",
  "shortlisted",
  "tailored",
  "applied",
  "interviewing",
  "offer",
  "rejected",
];

export const REC_RANK: Record<string, number> = {
  strong_apply: 4,
  apply: 3,
  stretch: 2,
  skip: 1,
};

export const STATUS_RANK: Record<string, number> = {
  discovered: 1,
  shortlisted: 2,
  tailored: 3,
  applied: 4,
  interviewing: 5,
  offer: 6,
  rejected: 7,
};

export interface NormalizedJobRecord {
  jobId: number;
  externalId: string | null;
  pipelineRunId: number | null;
  title: string;
  company: string;
  source: string;
  location: string | null;
  isRemote: boolean;
  isManual: boolean;
  salaryText: string | null;
  url: string;
  postedAt: string | null;
  jobCreatedAt: string | null;
  latestEvaluation: ATSEvaluation | null;
  applicationStatus: ApplicationStatus | null;
  applicationNotes: string | null;
  appliedAt: string | null;
  followUpAt: string | null;
  applicationUpdatedAt: string | null;
  applicationCreatedAt: string | null;
  warmContactsCount: number;
  artifactsCount: number;
  hasTailoredResume: boolean;
  hasCoverLetter: boolean;
  matchScore: number | null;
  matchStatus: string | null;
  matchedSkills: string[];
  matchedRoleTerms: string[];
  meta: JobMetaSummary;
}

export interface UnifiedJobFilters {
  searchText: string;
  source: string;
  recommendation: string;
  workMode: "" | "remote" | "onsite";
  appStatus: string;
  locationText: string;
  skillText: string;
  entryMode: "" | "manual" | "auto" | "evaluated" | "unrated" | "queued";
  jobType: string;
  jobLevel: string;
  department: string;
  industry: string;
  modelUsed: string;
  runId: string;
  minOverall: number;
  maxOverall: number;
  minKeyword: number;
  minSkills: number;
  minExperience: number;
  minReadability: number;
  minMatch: number;
  minSalaryK: number;
  postedWithinDays: number;
  fetchedWithinDays: number;
  appliedWithinDays: number;
  updatedWithinDays: number;
  hasContacts: boolean;
  hasSalary: boolean;
  hasResume: boolean;
  hasCoverLetter: boolean;
  hasNotes: boolean;
  hasFollowUp: boolean;
  overdueFollowUp: boolean;
  appliedOnly: boolean;
}

export const DEFAULT_JOB_FILTERS: UnifiedJobFilters = {
  searchText: "",
  source: "",
  recommendation: "",
  workMode: "",
  appStatus: "",
  locationText: "",
  skillText: "",
  entryMode: "",
  jobType: "",
  jobLevel: "",
  department: "",
  industry: "",
  modelUsed: "",
  runId: "",
  minOverall: 0,
  maxOverall: 100,
  minKeyword: 0,
  minSkills: 0,
  minExperience: 0,
  minReadability: 0,
  minMatch: 0,
  minSalaryK: 0,
  postedWithinDays: 0,
  fetchedWithinDays: 0,
  appliedWithinDays: 0,
  updatedWithinDays: 0,
  hasContacts: false,
  hasSalary: false,
  hasResume: false,
  hasCoverLetter: false,
  hasNotes: false,
  hasFollowUp: false,
  overdueFollowUp: false,
  appliedOnly: false,
};

export function scoreClass(score: number | undefined | null): string {
  if (score === undefined || score === null) return "pill";
  if (score >= 80) return "pill-green";
  if (score >= 65) return "pill-blue";
  if (score >= 45) return "pill-amber";
  return "pill-red";
}

export function formatShortDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  const ts = Date.parse(iso);
  if (Number.isNaN(ts)) return "—";
  return new Date(ts).toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    year: "2-digit",
  });
}

export function isWithinDays(iso: string | null | undefined, days: number): boolean {
  if (!days || days <= 0) return true;
  if (!iso) return false;
  const ts = Date.parse(iso);
  if (Number.isNaN(ts)) return false;
  const cutoff = Date.now() - days * 86_400_000;
  return ts >= cutoff;
}

export function isOverdueDate(iso: string | null | undefined): boolean {
  if (!iso) return false;
  const ts = Date.parse(iso);
  if (Number.isNaN(ts)) return false;
  return ts < Date.now();
}

export function formatSalaryShort(annual: number | null | undefined, fallbackText?: string | null): string {
  if (fallbackText && fallbackText.trim()) return fallbackText;
  if (annual !== null && annual !== undefined) {
    return `~$${Math.round(annual / 1000)}k/yr`;
  }
  return "—";
}

export function matchesUnifiedFilters(rec: NormalizedJobRecord, f: UnifiedJobFilters): boolean {
  const ev = rec.latestEvaluation;

  if (f.source && rec.source !== f.source) return false;
  if (f.workMode === "remote" && !rec.isRemote) return false;
  if (f.workMode === "onsite" && rec.isRemote) return false;

  if (f.recommendation) {
    if (f.recommendation === "unrated") {
      if (ev !== null) return false;
    } else if (ev?.recommendation !== f.recommendation) {
      return false;
    }
  }

  if (f.appStatus) {
    if (f.appStatus === "untracked") {
      if (rec.applicationStatus !== null) return false;
    } else if (rec.applicationStatus !== f.appStatus) {
      return false;
    }
  }

  if (f.entryMode === "manual" && !rec.isManual) return false;
  if (f.entryMode === "auto" && rec.isManual) return false;
  if (f.entryMode === "evaluated" && !ev) return false;
  if (f.entryMode === "unrated" && Boolean(ev)) return false;
  if (f.entryMode === "queued" && rec.matchStatus !== "queued" && rec.matchStatus !== "evaluating") {
    return false;
  }

  if (f.minOverall > 0 && (!ev || ev.overall_score < f.minOverall)) return false;
  if (f.maxOverall < 100 && (!ev || ev.overall_score > f.maxOverall)) return false;
  if (f.minKeyword > 0 && (!ev || ev.ats_keyword_score < f.minKeyword)) return false;
  if (f.minSkills > 0 && (!ev || ev.skills_match_score < f.minSkills)) return false;
  if (f.minExperience > 0 && (!ev || ev.experience_match_score < f.minExperience)) return false;
  if (f.minReadability > 0 && (!ev || ev.ats_readability_score < f.minReadability)) return false;
  if (f.minMatch > 0 && (rec.matchScore === null || rec.matchScore < f.minMatch)) return false;

  if (f.minSalaryK > 0) {
    const est = rec.meta.salary_estimate_annual;
    if (est === null || est === undefined || est < f.minSalaryK * 1000) return false;
  }

  if (f.jobType && rec.meta.job_type !== f.jobType) return false;
  if (f.jobLevel && rec.meta.job_level !== f.jobLevel) return false;
  if (f.department && rec.meta.department !== f.department) return false;
  if (f.industry && rec.meta.company_industry !== f.industry) return false;
  if (f.modelUsed && ev?.model_used !== f.modelUsed) return false;
  if (f.runId && String(rec.pipelineRunId ?? "") !== f.runId) return false;

  if (f.hasContacts && rec.warmContactsCount <= 0) return false;
  if (f.hasSalary && !(rec.salaryText && rec.salaryText.trim())) return false;
  if (f.hasResume && !rec.hasTailoredResume) return false;
  if (f.hasCoverLetter && !rec.hasCoverLetter) return false;
  if (f.hasNotes && !(rec.applicationNotes && rec.applicationNotes.trim())) return false;
  if (f.hasFollowUp && !rec.followUpAt) return false;
  if (f.overdueFollowUp && !isOverdueDate(rec.followUpAt)) return false;
  if (f.appliedOnly && !rec.appliedAt) return false;

  if (!isWithinDays(rec.postedAt, f.postedWithinDays)) return false;
  if (!isWithinDays(rec.jobCreatedAt, f.fetchedWithinDays)) return false;
  if (!isWithinDays(rec.appliedAt, f.appliedWithinDays)) return false;
  if (!isWithinDays(rec.applicationUpdatedAt, f.updatedWithinDays)) return false;

  if (f.locationText.trim()) {
    const lq = f.locationText.trim().toLowerCase();
    const loc = (rec.location || (rec.isRemote ? "remote" : "")).toLowerCase();
    if (!loc.includes(lq)) return false;
  }

  if (f.skillText.trim()) {
    const sq = f.skillText.trim().toLowerCase();
    const haystack = [
      ...rec.matchedSkills,
      ...rec.matchedRoleTerms,
      ...rec.meta.tags,
      ...(ev?.matched_keywords || []),
      ...(ev?.missing_keywords || []),
      ...(ev?.strengths || []),
      ...(ev?.gaps || []),
    ]
      .join(" ")
      .toLowerCase();
    if (!haystack.includes(sq)) return false;
  }

  if (f.searchText.trim()) {
    const q = f.searchText.trim().toLowerCase();
    const fullHaystack = [
      rec.title,
      rec.company,
      rec.source,
      rec.location || "",
      rec.salaryText || "",
      rec.applicationStatus || "",
      rec.applicationNotes || "",
      rec.externalId || "",
      rec.pipelineRunId ? `run ${rec.pipelineRunId} #${rec.pipelineRunId}` : "",
      rec.meta.job_type || "",
      rec.meta.job_level || "",
      rec.meta.department || "",
      rec.meta.company_industry || "",
      ...rec.meta.tags,
      ...rec.matchedSkills,
      ...rec.matchedRoleTerms,
      ...(ev?.matched_keywords || []),
      ...(ev?.missing_keywords || []),
      ev?.rationale || "",
      ev?.model_used || "",
    ]
      .join(" ")
      .toLowerCase();
    if (!fullHaystack.includes(q)) return false;
  }

  return true;
}

export function countActiveFilters(
  f: UnifiedJobFilters,
  options?: { ignoreAppStatus?: boolean }
): number {
  let n = 0;
  if (f.searchText.trim()) n++;
  if (f.source) n++;
  if (f.recommendation) n++;
  if (f.workMode) n++;
  if (!options?.ignoreAppStatus && f.appStatus) n++;
  if (f.locationText.trim()) n++;
  if (f.skillText.trim()) n++;
  if (f.entryMode) n++;
  if (f.jobType) n++;
  if (f.jobLevel) n++;
  if (f.department) n++;
  if (f.industry) n++;
  if (f.modelUsed) n++;
  if (f.runId) n++;
  if (f.minOverall > 0) n++;
  if (f.maxOverall < 100) n++;
  if (f.minKeyword > 0) n++;
  if (f.minSkills > 0) n++;
  if (f.minExperience > 0) n++;
  if (f.minReadability > 0) n++;
  if (f.minMatch > 0) n++;
  if (f.minSalaryK > 0) n++;
  if (f.postedWithinDays > 0) n++;
  if (f.fetchedWithinDays > 0) n++;
  if (f.appliedWithinDays > 0) n++;
  if (f.updatedWithinDays > 0) n++;
  if (f.hasContacts) n++;
  if (f.hasSalary) n++;
  if (f.hasResume) n++;
  if (f.hasCoverLetter) n++;
  if (f.hasNotes) n++;
  if (f.hasFollowUp) n++;
  if (f.overdueFollowUp) n++;
  if (f.appliedOnly) n++;
  return n;
}

export interface JobFilterFacetOptions {
  sources: string[];
  jobTypes: string[];
  jobLevels: string[];
  departments: string[];
  industries: string[];
  models: string[];
  runIds: string[];
}

export function collectFacetOptions(records: NormalizedJobRecord[]): JobFilterFacetOptions {
  const uniq = (arr: Array<string | null | undefined>) =>
    Array.from(new Set(arr.map((s) => (s || "").trim()).filter(Boolean))).sort((a, b) =>
      a.localeCompare(b, undefined, { numeric: true })
    );

  return {
    sources: uniq(records.map((r) => r.source)),
    jobTypes: uniq(records.map((r) => r.meta.job_type)),
    jobLevels: uniq(records.map((r) => r.meta.job_level)),
    departments: uniq(records.map((r) => r.meta.department)),
    industries: uniq(records.map((r) => r.meta.company_industry)),
    models: uniq(records.map((r) => r.latestEvaluation?.model_used)),
    runIds: Array.from(
      new Set(
        records
          .map((r) => r.pipelineRunId)
          .filter((id): id is number => id !== null && id !== undefined)
      )
    )
      .sort((a, b) => b - a)
      .map(String),
  };
}

interface JobFiltersPanelProps {
  filters: UnifiedJobFilters;
  facets: JobFilterFacetOptions;
  filtersOpen: boolean;
  hideAppStatusFilter?: boolean;
  isTrackerMode?: boolean;
  onChange: (updater: (prev: UnifiedJobFilters) => UnifiedJobFilters) => void;
}

export function JobFiltersPanel({
  filters,
  facets,
  filtersOpen,
  hideAppStatusFilter = false,
  isTrackerMode = false,
  onChange,
}: JobFiltersPanelProps) {
  const setField = <K extends keyof UnifiedJobFilters>(key: K, val: UnifiedJobFilters[K]) => {
    onChange((prev) => ({ ...prev, [key]: val }));
  };

  const activeChips: Array<{ label: string; onClear: () => void }> = [];
  if (filters.searchText.trim()) {
    activeChips.push({ label: `Search: "${filters.searchText}"`, onClear: () => setField("searchText", "") });
  }
  if (filters.source) {
    activeChips.push({ label: `Platform: ${filters.source}`, onClear: () => setField("source", "") });
  }
  if (filters.recommendation) {
    activeChips.push({ label: `Rec: ${filters.recommendation}`, onClear: () => setField("recommendation", "") });
  }
  if (filters.workMode) {
    activeChips.push({ label: `Work: ${filters.workMode}`, onClear: () => setField("workMode", "") });
  }
  if (!hideAppStatusFilter && filters.appStatus) {
    activeChips.push({ label: `Stage: ${filters.appStatus}`, onClear: () => setField("appStatus", "") });
  }
  if (filters.locationText.trim()) {
    activeChips.push({ label: `Location: ${filters.locationText}`, onClear: () => setField("locationText", "") });
  }
  if (filters.skillText.trim()) {
    activeChips.push({ label: `Skill/Tag: ${filters.skillText}`, onClear: () => setField("skillText", "") });
  }
  if (filters.entryMode) {
    activeChips.push({ label: `Type: ${filters.entryMode}`, onClear: () => setField("entryMode", "") });
  }
  if (filters.jobType) {
    activeChips.push({ label: `Employment: ${filters.jobType}`, onClear: () => setField("jobType", "") });
  }
  if (filters.jobLevel) {
    activeChips.push({ label: `Level: ${filters.jobLevel}`, onClear: () => setField("jobLevel", "") });
  }
  if (filters.department) {
    activeChips.push({ label: `Dept: ${filters.department}`, onClear: () => setField("department", "") });
  }
  if (filters.industry) {
    activeChips.push({ label: `Industry: ${filters.industry}`, onClear: () => setField("industry", "") });
  }
  if (filters.modelUsed) {
    activeChips.push({ label: `Model: ${filters.modelUsed}`, onClear: () => setField("modelUsed", "") });
  }
  if (filters.runId) {
    activeChips.push({ label: `Run #${filters.runId}`, onClear: () => setField("runId", "") });
  }
  if (filters.minOverall > 0 || filters.maxOverall < 100) {
    activeChips.push({
      label: `Overall: ${filters.minOverall}–${filters.maxOverall}`,
      onClear: () => onChange((p) => ({ ...p, minOverall: 0, maxOverall: 100 })),
    });
  }
  if (filters.minKeyword > 0) {
    activeChips.push({ label: `KW >= ${filters.minKeyword}%`, onClear: () => setField("minKeyword", 0) });
  }
  if (filters.minSkills > 0) {
    activeChips.push({ label: `Skills >= ${filters.minSkills}%`, onClear: () => setField("minSkills", 0) });
  }
  if (filters.minExperience > 0) {
    activeChips.push({ label: `Exp >= ${filters.minExperience}%`, onClear: () => setField("minExperience", 0) });
  }
  if (filters.minReadability > 0) {
    activeChips.push({ label: `Read >= ${filters.minReadability}%`, onClear: () => setField("minReadability", 0) });
  }
  if (filters.minMatch > 0) {
    activeChips.push({ label: `Pre-Match >= ${filters.minMatch}%`, onClear: () => setField("minMatch", 0) });
  }
  if (filters.minSalaryK > 0) {
    activeChips.push({ label: `Salary >= $${filters.minSalaryK}k`, onClear: () => setField("minSalaryK", 0) });
  }
  if (filters.postedWithinDays > 0) {
    activeChips.push({ label: `Posted <= ${filters.postedWithinDays}d`, onClear: () => setField("postedWithinDays", 0) });
  }
  if (filters.fetchedWithinDays > 0) {
    activeChips.push({ label: `Fetched <= ${filters.fetchedWithinDays}d`, onClear: () => setField("fetchedWithinDays", 0) });
  }
  if (filters.appliedWithinDays > 0) {
    activeChips.push({ label: `Applied <= ${filters.appliedWithinDays}d`, onClear: () => setField("appliedWithinDays", 0) });
  }
  if (filters.updatedWithinDays > 0) {
    activeChips.push({ label: `Updated <= ${filters.updatedWithinDays}d`, onClear: () => setField("updatedWithinDays", 0) });
  }
  if (filters.hasContacts) activeChips.push({ label: "Warm Contacts", onClear: () => setField("hasContacts", false) });
  if (filters.hasSalary) activeChips.push({ label: "Has Salary", onClear: () => setField("hasSalary", false) });
  if (filters.hasResume) activeChips.push({ label: "Tailored CV", onClear: () => setField("hasResume", false) });
  if (filters.hasCoverLetter) activeChips.push({ label: "Cover Letter", onClear: () => setField("hasCoverLetter", false) });
  if (filters.hasNotes) activeChips.push({ label: "Has Notes", onClear: () => setField("hasNotes", false) });
  if (filters.hasFollowUp) activeChips.push({ label: "Has Follow-Up", onClear: () => setField("hasFollowUp", false) });
  if (filters.overdueFollowUp) activeChips.push({ label: "Overdue Follow-Up", onClear: () => setField("overdueFollowUp", false) });
  if (filters.appliedOnly) activeChips.push({ label: "Applied Only", onClear: () => setField("appliedOnly", false) });

  return (
    <div>
      {/* Quick Always-Visible Filter Bar */}
      <div className="dt-quickbar">
        <div className="input-icon">
          <Search size={15} />
          <input
            className="input"
            placeholder="Search jobs, companies, skills, notes…"
            value={filters.searchText}
            onChange={(e) => setField("searchText", e.target.value)}
            aria-label="Search"
          />
        </div>

        <select
          className="select"
          value={filters.source}
          onChange={(e) => setField("source", e.target.value)}
          aria-label="Source"
        >
          <option value="">All sources</option>
          {facets.sources.map((src) => (
            <option key={src} value={src}>
              {src}
            </option>
          ))}
        </select>

        <select
          className="select"
          value={filters.recommendation}
          onChange={(e) => setField("recommendation", e.target.value)}
          aria-label="Recommendation"
        >
          <option value="">Any verdict</option>
          <option value="strong_apply">Strong apply (80+)</option>
          <option value="apply">Apply (65–79)</option>
          <option value="stretch">Stretch (45–64)</option>
          <option value="skip">Skip (under 45)</option>
          <option value="unrated">Not rated</option>
        </select>

        <select
          className="select"
          value={filters.workMode}
          onChange={(e) => setField("workMode", e.target.value as "" | "remote" | "onsite")}
          aria-label="Work mode"
        >
          <option value="">Any work mode</option>
          <option value="remote">Remote</option>
          <option value="onsite">On-site / hybrid</option>
        </select>

        {!hideAppStatusFilter && (
          <select
            className="select"
            value={filters.appStatus}
            onChange={(e) => setField("appStatus", e.target.value)}
            aria-label="Stage"
          >
            <option value="">Any stage</option>
            <option value="untracked">Not tracked</option>
            {STATUS_OPTIONS.map((st) => (
              <option key={st} value={st}>
                {st.charAt(0).toUpperCase() + st.slice(1)}
              </option>
            ))}
          </select>
        )}
      </div>

      {/* Collapsible Full Metadata & Score Filters Drawer */}
      {filtersOpen && (
        <div className="dt-filter-panel">
          <div className="dt-filter-grid">
            <div className="field" style={{ marginBottom: 0 }}>
              <label>Location Contains</label>
              <input
                className="input"
                placeholder="e.g. Berlin, Remote, US..."
                value={filters.locationText}
                onChange={(e) => setField("locationText", e.target.value)}
              />
            </div>

            <div className="field" style={{ marginBottom: 0 }}>
              <label>Skill / Keyword / Tag</label>
              <input
                className="input"
                placeholder="e.g. Python, Kubernetes, Gap..."
                value={filters.skillText}
                onChange={(e) => setField("skillText", e.target.value)}
              />
            </div>

            <div className="field" style={{ marginBottom: 0 }}>
              <label>Entry / Evaluation State</label>
              <select
                className="select"
                value={filters.entryMode}
                onChange={(e) =>
                  setField(
                    "entryMode",
                    e.target.value as UnifiedJobFilters["entryMode"]
                  )
                }
              >
                <option value="">Any</option>
                <option value="evaluated">ATS Evaluated</option>
                <option value="unrated">Not Yet Rated</option>
                <option value="queued">Queued / Evaluating</option>
                <option value="manual">Manual Added Only</option>
                <option value="auto">Auto-Fetched Only</option>
              </select>
            </div>

            <div className="field" style={{ marginBottom: 0 }}>
              <label>Employment Type</label>
              <select
                className="select"
                value={filters.jobType}
                onChange={(e) => setField("jobType", e.target.value)}
              >
                <option value="">Any ({facets.jobTypes.length})</option>
                {facets.jobTypes.map((v) => (
                  <option key={v} value={v}>
                    {v}
                  </option>
                ))}
              </select>
            </div>

            <div className="field" style={{ marginBottom: 0 }}>
              <label>Seniority / Level</label>
              <select
                className="select"
                value={filters.jobLevel}
                onChange={(e) => setField("jobLevel", e.target.value)}
              >
                <option value="">Any ({facets.jobLevels.length})</option>
                {facets.jobLevels.map((v) => (
                  <option key={v} value={v}>
                    {v}
                  </option>
                ))}
              </select>
            </div>

            <div className="field" style={{ marginBottom: 0 }}>
              <label>Department / Category</label>
              <select
                className="select"
                value={filters.department}
                onChange={(e) => setField("department", e.target.value)}
              >
                <option value="">Any ({facets.departments.length})</option>
                {facets.departments.map((v) => (
                  <option key={v} value={v}>
                    {v}
                  </option>
                ))}
              </select>
            </div>

            <div className="field" style={{ marginBottom: 0 }}>
              <label>Industry</label>
              <select
                className="select"
                value={filters.industry}
                onChange={(e) => setField("industry", e.target.value)}
              >
                <option value="">Any ({facets.industries.length})</option>
                {facets.industries.map((v) => (
                  <option key={v} value={v}>
                    {v}
                  </option>
                ))}
              </select>
            </div>

            <div className="field" style={{ marginBottom: 0 }}>
              <label>AI Model Used</label>
              <select
                className="select"
                value={filters.modelUsed}
                onChange={(e) => setField("modelUsed", e.target.value)}
              >
                <option value="">Any Model</option>
                {facets.models.map((v) => (
                  <option key={v} value={v}>
                    {v}
                  </option>
                ))}
              </select>
            </div>

            <div className="field" style={{ marginBottom: 0 }}>
              <label>Pipeline Run #</label>
              <select
                className="select"
                value={filters.runId}
                onChange={(e) => setField("runId", e.target.value)}
              >
                <option value="">Any Run</option>
                {facets.runIds.map((id) => (
                  <option key={id} value={id}>
                    Run #{id}
                  </option>
                ))}
              </select>
            </div>

            <div className="field" style={{ marginBottom: 0 }}>
              <label>Overall Score: {filters.minOverall}–{filters.maxOverall}</label>
              <div className="row" style={{ gap: 6 }}>
                <input
                  type="number"
                  className="input"
                  min={0}
                  max={100}
                  value={filters.minOverall}
                  onChange={(e) => setField("minOverall", Math.max(0, Math.min(100, Number(e.target.value) || 0)))}
                  placeholder="Min"
                />
                <input
                  type="number"
                  className="input"
                  min={0}
                  max={100}
                  value={filters.maxOverall}
                  onChange={(e) =>
                    setField("maxOverall", Math.max(0, Math.min(100, Number(e.target.value) || 100)))
                  }
                  placeholder="Max"
                />
              </div>
            </div>

            <div className="field" style={{ marginBottom: 0 }}>
              <label>Min Keyword / Skills %</label>
              <div className="row" style={{ gap: 6 }}>
                <input
                  type="number"
                  className="input"
                  min={0}
                  max={100}
                  value={filters.minKeyword || ""}
                  placeholder="KW %"
                  onChange={(e) => setField("minKeyword", Math.max(0, Number(e.target.value) || 0))}
                />
                <input
                  type="number"
                  className="input"
                  min={0}
                  max={100}
                  value={filters.minSkills || ""}
                  placeholder="Skills %"
                  onChange={(e) => setField("minSkills", Math.max(0, Number(e.target.value) || 0))}
                />
              </div>
            </div>

            <div className="field" style={{ marginBottom: 0 }}>
              <label>Min Exp / Readability / Pre-Match %</label>
              <div className="row" style={{ gap: 6 }}>
                <input
                  type="number"
                  className="input"
                  min={0}
                  max={100}
                  value={filters.minExperience || ""}
                  placeholder="Exp"
                  onChange={(e) => setField("minExperience", Math.max(0, Number(e.target.value) || 0))}
                />
                <input
                  type="number"
                  className="input"
                  min={0}
                  max={100}
                  value={filters.minReadability || ""}
                  placeholder="Read"
                  onChange={(e) => setField("minReadability", Math.max(0, Number(e.target.value) || 0))}
                />
                <input
                  type="number"
                  className="input"
                  min={0}
                  max={100}
                  value={filters.minMatch || ""}
                  placeholder="Pre"
                  onChange={(e) => setField("minMatch", Math.max(0, Number(e.target.value) || 0))}
                />
              </div>
            </div>

            <div className="field" style={{ marginBottom: 0 }}>
              <label>Min Annual Salary ($k)</label>
              <input
                type="number"
                className="input"
                min={0}
                step={10}
                value={filters.minSalaryK || ""}
                placeholder="e.g. 120"
                onChange={(e) => setField("minSalaryK", Math.max(0, Number(e.target.value) || 0))}
              />
            </div>

            <div className="field" style={{ marginBottom: 0 }}>
              <label>Posted Within</label>
              <select
                className="select"
                value={filters.postedWithinDays}
                onChange={(e) => setField("postedWithinDays", Number(e.target.value))}
              >
                <option value={0}>Any time</option>
                <option value={1}>Last 24 hours</option>
                <option value={7}>Last 7 days</option>
                <option value={14}>Last 14 days</option>
                <option value={30}>Last 30 days</option>
              </select>
            </div>

            <div className="field" style={{ marginBottom: 0 }}>
              <label>Fetched / Archived Within</label>
              <select
                className="select"
                value={filters.fetchedWithinDays}
                onChange={(e) => setField("fetchedWithinDays", Number(e.target.value))}
              >
                <option value={0}>Any time</option>
                <option value={1}>Last 24 hours</option>
                <option value={7}>Last 7 days</option>
                <option value={30}>Last 30 days</option>
              </select>
            </div>

            {isTrackerMode && (
              <>
                <div className="field" style={{ marginBottom: 0 }}>
                  <label>Applied Within</label>
                  <select
                    className="select"
                    value={filters.appliedWithinDays}
                    onChange={(e) => setField("appliedWithinDays", Number(e.target.value))}
                  >
                    <option value={0}>Any time</option>
                    <option value={3}>Last 3 days</option>
                    <option value={7}>Last 7 days</option>
                    <option value={14}>Last 14 days</option>
                    <option value={30}>Last 30 days</option>
                  </select>
                </div>

                <div className="field" style={{ marginBottom: 0 }}>
                  <label>Tracker Updated Within</label>
                  <select
                    className="select"
                    value={filters.updatedWithinDays}
                    onChange={(e) => setField("updatedWithinDays", Number(e.target.value))}
                  >
                    <option value={0}>Any time</option>
                    <option value={1}>Last 24 hours</option>
                    <option value={7}>Last 7 days</option>
                    <option value={30}>Last 30 days</option>
                  </select>
                </div>
              </>
            )}
          </div>

          {/* Boolean Quick Toggle Chips */}
          <div className="checkbox-row" style={{ margin: "12px 0 0" }}>
            <label className="checkbox-chip">
              <input
                type="checkbox"
                checked={filters.hasContacts}
                onChange={(e) => setField("hasContacts", e.target.checked)}
              />
              Has Warm Contacts
            </label>
            <label className="checkbox-chip">
              <input
                type="checkbox"
                checked={filters.hasSalary}
                onChange={(e) => setField("hasSalary", e.target.checked)}
              />
              Has Salary Info
            </label>
            <label className="checkbox-chip">
              <input
                type="checkbox"
                checked={filters.hasResume}
                onChange={(e) => setField("hasResume", e.target.checked)}
              />
              Has Tailored Resume
            </label>
            <label className="checkbox-chip">
              <input
                type="checkbox"
                checked={filters.hasCoverLetter}
                onChange={(e) => setField("hasCoverLetter", e.target.checked)}
              />
              Has Cover Letter
            </label>
            <label className="checkbox-chip">
              <input
                type="checkbox"
                checked={filters.hasNotes}
                onChange={(e) => setField("hasNotes", e.target.checked)}
              />
              Has Notes
            </label>
            {isTrackerMode && (
              <>
                <label className="checkbox-chip">
                  <input
                    type="checkbox"
                    checked={filters.appliedOnly}
                    onChange={(e) => setField("appliedOnly", e.target.checked)}
                  />
                  Applied Only
                </label>
                <label className="checkbox-chip">
                  <input
                    type="checkbox"
                    checked={filters.hasFollowUp}
                    onChange={(e) => setField("hasFollowUp", e.target.checked)}
                  />
                  Has Follow-Up Date
                </label>
                <label className="checkbox-chip">
                  <input
                    type="checkbox"
                    checked={filters.overdueFollowUp}
                    onChange={(e) => setField("overdueFollowUp", e.target.checked)}
                  />
                  Overdue Follow-Up
                </label>
              </>
            )}
          </div>
        </div>
      )}

      {/* Active Filter Chips Strip */}
      {activeChips.length > 0 && (
        <div className="dt-chip-bar">
          {activeChips.map((chip) => (
            <button
              key={chip.label}
              type="button"
              className="dt-filter-chip"
              onClick={chip.onClear}
              title="Click to remove filter"
            >
              <span>{chip.label}</span>
              <X size={11} />
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

interface BuildColumnsOptions<T> {
  toRecord: (row: T) => NormalizedJobRecord;
  onSelectJob: (jobId: number) => void;
  renderTrackerCell?: (row: T, rec: NormalizedJobRecord) => ReactNode;
  renderNotesCell?: (row: T, rec: NormalizedJobRecord) => ReactNode;
  renderFollowUpCell?: (row: T, rec: NormalizedJobRecord) => ReactNode;
}

export function buildAllJobColumns<T>({
  toRecord,
  onSelectJob,
  renderTrackerCell,
  renderNotesCell,
  renderFollowUpCell,
}: BuildColumnsOptions<T>): ColumnDef<T>[] {
  const cols: ColumnDef<T>[] = [
    // CORE
    {
      id: "overall_score",
      label: "Score",
      category: "Core",
      description: "Overall AI fit rating (0–100)",
      defaultVisible: true,
      sortType: "number",
      defaultSortDir: "desc",
      minWidth: 105,
      sortValue: (r) => toRecord(r).latestEvaluation?.overall_score ?? null,
      csvValue: (r) => {
        const sc = toRecord(r).latestEvaluation?.overall_score;
        return sc !== undefined && sc !== null ? String(Math.round(sc)) : "";
      },
      renderCell: (r) => {
        const rec = toRecord(r);
        const ev = rec.latestEvaluation;
        if (ev) {
          return (
            <span className={`score-badge ${scoreClass(ev.overall_score)}`}>
              {Math.round(ev.overall_score)}
            </span>
          );
        }
        if (rec.matchStatus === "evaluating" || rec.matchStatus === "queued") {
          return (
            <span className="pill pill-blue">
              {rec.matchStatus === "evaluating" ? "Rating…" : "Queued"}
            </span>
          );
        }
        if (rec.matchScore !== null) {
          return (
            <span className="subtle small tabular" title="Keyword pre-match, not yet rated by AI">
              Pre {Math.round(rec.matchScore)}%
            </span>
          );
        }
        return <span className="subtle">—</span>;
      },
    },
    {
      id: "title",
      label: "Role",
      category: "Core",
      description: "Job title — click to open",
      defaultVisible: true,
      sortType: "string",
      defaultSortDir: "asc",
      minWidth: 220,
      sortValue: (r) => toRecord(r).title,
      renderCell: (r) => {
        const rec = toRecord(r);
        return (
          <div>
            <button
              type="button"
              className="dt-title-link"
              onClick={() => onSelectJob(rec.jobId)}
            >
              {rec.title}
            </button>
            {rec.isManual && (
              <span className="pill pill-blue" style={{ marginLeft: 6 }}>
                Manual
              </span>
            )}
          </div>
        );
      },
    },
    {
      id: "company",
      label: "Company",
      category: "Core",
      description: "Employer name",
      defaultVisible: true,
      sortType: "string",
      defaultSortDir: "asc",
      minWidth: 150,
      sortValue: (r) => toRecord(r).company,
      renderCell: (r) => <strong>{toRecord(r).company}</strong>,
    },
    {
      id: "source",
      label: "Source",
      category: "Core",
      description: "Ingestion source (LinkedIn, Indeed, Greenhouse, Remotive...)",
      defaultVisible: true,
      sortType: "string",
      defaultSortDir: "asc",
      minWidth: 115,
      sortValue: (r) => toRecord(r).source,
      renderCell: (r) => <span className="tag">{toRecord(r).source || "—"}</span>,
    },
    {
      id: "location",
      label: "Location",
      category: "Core",
      description: "Posting location text",
      sortType: "string",
      defaultSortDir: "asc",
      minWidth: 150,
      sortValue: (r) => toRecord(r).location || (toRecord(r).isRemote ? "Remote" : null),
      renderCell: (r) => {
        const rec = toRecord(r);
        return (
          <span className="muted">
            {rec.location || (rec.isRemote ? "Remote" : "Unspecified")}
          </span>
        );
      },
    },
    {
      id: "is_remote",
      label: "Work Mode",
      category: "Core",
      description: "Remote vs Onsite/Hybrid",
      sortType: "boolean",
      defaultSortDir: "desc",
      minWidth: 105,
      sortValue: (r) => toRecord(r).isRemote,
      csvValue: (r) => (toRecord(r).isRemote ? "Remote" : "Onsite/Hybrid"),
      renderCell: (r) =>
        toRecord(r).isRemote ? (
          <span className="pill pill-green">Remote</span>
        ) : (
          <span className="pill">Onsite</span>
        ),
    },
    {
      id: "salary",
      label: "Salary",
      category: "Core",
      description: "Parsed compensation estimate & raw salary range",
      sortType: "number",
      defaultSortDir: "desc",
      minWidth: 140,
      sortValue: (r) => toRecord(r).meta.salary_estimate_annual,
      csvValue: (r) => {
        const rec = toRecord(r);
        return formatSalaryShort(rec.meta.salary_estimate_annual, rec.salaryText);
      },
      renderCell: (r) => {
        const rec = toRecord(r);
        const text = formatSalaryShort(rec.meta.salary_estimate_annual, rec.salaryText);
        return text === "—" ? (
          <span className="muted">—</span>
        ) : (
          <span style={{ fontWeight: 500 }}>{text}</span>
        );
      },
    },
    {
      id: "is_manual",
      label: "Entry Mode",
      category: "Core",
      description: "Manual URL/JD vs Automated Platform Fetch",
      sortType: "boolean",
      defaultSortDir: "desc",
      minWidth: 110,
      sortValue: (r) => toRecord(r).isManual,
      csvValue: (r) => (toRecord(r).isManual ? "Manual" : "Auto"),
      renderCell: (r) =>
        toRecord(r).isManual ? (
          <span className="pill pill-blue">Manual</span>
        ) : (
          <span className="pill">Auto</span>
        ),
    },

    // ATS SCORES
    {
      id: "recommendation",
      label: "Recommendation",
      category: "ATS Scores",
      description: "AI hiring verdict (Strong Apply / Apply / Stretch / Skip)",
      defaultVisible: true,
      sortType: "number",
      defaultSortDir: "desc",
      minWidth: 135,
      sortValue: (r) => {
        const recStr = toRecord(r).latestEvaluation?.recommendation;
        return recStr ? REC_RANK[recStr] ?? 0 : null;
      },
      csvValue: (r) => toRecord(r).latestEvaluation?.recommendation || "",
      renderCell: (r) => {
        const ev = toRecord(r).latestEvaluation;
        return ev ? (
          <span className={`pill cap ${scoreClass(ev.overall_score)}`}>
            {ev.recommendation.replace("_", " ")}
          </span>
        ) : (
          <span className="muted">—</span>
        );
      },
    },
    {
      id: "ats_breakdown",
      label: "Breakdown",
      category: "ATS Scores",
      description: "Keyword, skills and experience scores (sorts by keywords)",
      defaultVisible: true,
      sortType: "number",
      defaultSortDir: "desc",
      minWidth: 215,
      sortValue: (r) => toRecord(r).latestEvaluation?.ats_keyword_score ?? null,
      csvValue: (r) => {
        const ev = toRecord(r).latestEvaluation;
        return ev
          ? `KW:${Math.round(ev.ats_keyword_score)}% Skills:${Math.round(
              ev.skills_match_score
            )}% Exp:${Math.round(ev.experience_match_score)}%`
          : "";
      },
      renderCell: (r) => {
        const rec = toRecord(r);
        const ev = rec.latestEvaluation;
        if (ev) {
          return (
            <span className="small tabular muted">
              Keywords {Math.round(ev.ats_keyword_score)}
              <span className="subtle"> · </span>
              Skills {Math.round(ev.skills_match_score)}
              <span className="subtle"> · </span>
              Exp {Math.round(ev.experience_match_score)}
            </span>
          );
        }
        if (rec.matchedSkills.length > 0) {
          return (
            <div className="tag-list">
              {rec.matchedSkills.slice(0, 4).map((sk) => (
                <span key={sk} className="tag tag-green">
                  {sk}
                </span>
              ))}
            </div>
          );
        }
        return <span className="subtle">—</span>;
      },
    },
    {
      id: "ats_keyword_score",
      label: "Keyword %",
      category: "ATS Scores",
      description: "Exact ATS keyword overlap score",
      sortType: "number",
      defaultSortDir: "desc",
      minWidth: 105,
      sortValue: (r) => toRecord(r).latestEvaluation?.ats_keyword_score ?? null,
      renderCell: (r) => {
        const val = toRecord(r).latestEvaluation?.ats_keyword_score;
        return val !== undefined ? `${Math.round(val)}%` : <span className="muted">—</span>;
      },
    },
    {
      id: "skills_match_score",
      label: "Skills %",
      category: "ATS Scores",
      description: "Required & preferred technical skills score",
      sortType: "number",
      defaultSortDir: "desc",
      minWidth: 100,
      sortValue: (r) => toRecord(r).latestEvaluation?.skills_match_score ?? null,
      renderCell: (r) => {
        const val = toRecord(r).latestEvaluation?.skills_match_score;
        return val !== undefined ? `${Math.round(val)}%` : <span className="muted">—</span>;
      },
    },
    {
      id: "experience_match_score",
      label: "Experience %",
      category: "ATS Scores",
      description: "Domain & seniority alignment score",
      sortType: "number",
      defaultSortDir: "desc",
      minWidth: 115,
      sortValue: (r) => toRecord(r).latestEvaluation?.experience_match_score ?? null,
      renderCell: (r) => {
        const val = toRecord(r).latestEvaluation?.experience_match_score;
        return val !== undefined ? `${Math.round(val)}%` : <span className="muted">—</span>;
      },
    },
    {
      id: "ats_readability_score",
      label: "Readability %",
      category: "ATS Scores",
      description: "ATS parser readability score",
      sortType: "number",
      defaultSortDir: "desc",
      minWidth: 120,
      sortValue: (r) => toRecord(r).latestEvaluation?.ats_readability_score ?? null,
      renderCell: (r) => {
        const val = toRecord(r).latestEvaluation?.ats_readability_score;
        return val !== undefined ? `${Math.round(val)}%` : <span className="muted">—</span>;
      },
    },
    {
      id: "matched_keywords",
      label: "Matched Keywords",
      category: "ATS Scores",
      description: "Count & top ATS keywords found in your CV",
      sortType: "number",
      defaultSortDir: "desc",
      minWidth: 190,
      sortValue: (r) => {
        const ev = toRecord(r).latestEvaluation;
        return ev ? ev.matched_keywords.length : null;
      },
      csvValue: (r) => (toRecord(r).latestEvaluation?.matched_keywords || []).join("; "),
      renderCell: (r) => {
        const kws = toRecord(r).latestEvaluation?.matched_keywords || [];
        if (kws.length === 0) return <span className="muted">—</span>;
        return (
          <div className="tag-list">
            {kws.slice(0, 4).map((k) => (
              <span key={k} className="tag tag-green">
                {k}
              </span>
            ))}
            {kws.length > 4 && <span className="muted">+{kws.length - 4}</span>}
          </div>
        );
      },
    },
    {
      id: "missing_keywords",
      label: "Missing Keywords",
      category: "ATS Scores",
      description: "Count & top JD keywords missing from your CV",
      sortType: "number",
      defaultSortDir: "asc",
      minWidth: 190,
      sortValue: (r) => {
        const ev = toRecord(r).latestEvaluation;
        return ev ? ev.missing_keywords.length : null;
      },
      csvValue: (r) => (toRecord(r).latestEvaluation?.missing_keywords || []).join("; "),
      renderCell: (r) => {
        const kws = toRecord(r).latestEvaluation?.missing_keywords || [];
        if (kws.length === 0) return <span className="muted">—</span>;
        return (
          <div className="tag-list">
            {kws.slice(0, 4).map((k) => (
              <span key={k} className="tag tag-red">
                {k}
              </span>
            ))}
            {kws.length > 4 && <span className="muted">+{kws.length - 4}</span>}
          </div>
        );
      },
    },
    {
      id: "gaps_count",
      label: "Gaps Count",
      category: "ATS Scores",
      description: "Number of identified ATS gaps",
      sortType: "number",
      defaultSortDir: "asc",
      minWidth: 105,
      sortValue: (r) => {
        const ev = toRecord(r).latestEvaluation;
        return ev ? ev.gaps.length : null;
      },
      renderCell: (r) => {
        const ev = toRecord(r).latestEvaluation;
        return ev ? <span>{ev.gaps.length}</span> : <span className="muted">—</span>;
      },
    },
    {
      id: "model_used",
      label: "AI Model",
      category: "ATS Scores",
      description: "Provider and model used for latest ATS evaluation",
      sortType: "string",
      defaultSortDir: "asc",
      minWidth: 170,
      sortValue: (r) => toRecord(r).latestEvaluation?.model_used || null,
      renderCell: (r) => {
        const m = toRecord(r).latestEvaluation?.model_used;
        return m ? <code style={{ fontSize: "0.78rem" }}>{m}</code> : <span className="muted">—</span>;
      },
    },
    {
      id: "rationale",
      label: "ATS Rationale",
      category: "ATS Scores",
      description: "Summary explanation from ATS rating",
      sortType: "string",
      defaultSortDir: "asc",
      minWidth: 240,
      maxWidth: 320,
      sortValue: (r) => toRecord(r).latestEvaluation?.rationale || null,
      renderCell: (r) => {
        const txt = toRecord(r).latestEvaluation?.rationale;
        if (!txt) return <span className="muted">—</span>;
        return (
          <span className="muted" title={txt} style={{ fontSize: "0.79rem" }}>
            {txt.length > 95 ? `${txt.slice(0, 95)}...` : txt}
          </span>
        );
      },
    },

    // MATCHING & META
    {
      id: "match_score",
      label: "Pre-Filter %",
      category: "Matching & Meta",
      description: "Deterministic CV + Desired-Job relevance score",
      sortType: "number",
      defaultSortDir: "desc",
      minWidth: 115,
      sortValue: (r) => toRecord(r).matchScore,
      renderCell: (r) => {
        const ms = toRecord(r).matchScore;
        return ms !== null ? `${Math.round(ms)}%` : <span className="muted">—</span>;
      },
    },
    {
      id: "match_status",
      label: "Match Status",
      category: "Matching & Meta",
      description: "Queue / Evaluating / Evaluated / Archived state",
      sortType: "string",
      defaultSortDir: "asc",
      minWidth: 115,
      sortValue: (r) => toRecord(r).matchStatus || (toRecord(r).latestEvaluation ? "evaluated" : "archived"),
      renderCell: (r) => {
        const rec = toRecord(r);
        const st = rec.matchStatus || (rec.latestEvaluation ? "evaluated" : "archived");
        return <span className="pill cap">{st}</span>;
      },
    },
    {
      id: "matched_skills",
      label: "Matched CV Skills",
      category: "Matching & Meta",
      description: "Skills aligned between your CV/Preferences and the job",
      sortType: "number",
      defaultSortDir: "desc",
      minWidth: 200,
      sortValue: (r) => toRecord(r).matchedSkills.length || null,
      csvValue: (r) => toRecord(r).matchedSkills.join("; "),
      renderCell: (r) => {
        const skills = toRecord(r).matchedSkills;
        if (!skills.length) return <span className="muted">—</span>;
        return (
          <div className="tag-list">
            {skills.slice(0, 5).map((s) => (
              <span key={s} className="tag tag-green">
                {s}
              </span>
            ))}
          </div>
        );
      },
    },
    {
      id: "matched_role_terms",
      label: "Role Terms",
      category: "Matching & Meta",
      description: "Matched target-role terms",
      sortType: "string",
      defaultSortDir: "asc",
      minWidth: 145,
      sortValue: (r) => toRecord(r).matchedRoleTerms.join(", ") || null,
      renderCell: (r) => {
        const terms = toRecord(r).matchedRoleTerms;
        if (!terms.length) return <span className="muted">—</span>;
        return (
          <div className="tag-list">
            {terms.map((t) => (
              <span key={t} className="tag">
                {t}
              </span>
            ))}
          </div>
        );
      },
    },
    {
      id: "job_type",
      label: "Job Type",
      category: "Matching & Meta",
      description: "Full-time, contract, part-time…",
      sortType: "string",
      defaultSortDir: "asc",
      minWidth: 120,
      sortValue: (r) => toRecord(r).meta.job_type,
      renderCell: (r) => toRecord(r).meta.job_type || <span className="muted">—</span>,
    },
    {
      id: "job_level",
      label: "Level",
      category: "Matching & Meta",
      description: "Seniority / experience level metadata",
      sortType: "string",
      defaultSortDir: "asc",
      minWidth: 120,
      sortValue: (r) => toRecord(r).meta.job_level,
      renderCell: (r) => toRecord(r).meta.job_level || <span className="muted">—</span>,
    },
    {
      id: "department",
      label: "Department",
      category: "Matching & Meta",
      description: "Category, department, or team metadata",
      sortType: "string",
      defaultSortDir: "asc",
      minWidth: 145,
      sortValue: (r) => toRecord(r).meta.department,
      renderCell: (r) => toRecord(r).meta.department || <span className="muted">—</span>,
    },
    {
      id: "company_industry",
      label: "Industry",
      category: "Matching & Meta",
      description: "Company industry metadata when provided",
      sortType: "string",
      defaultSortDir: "asc",
      minWidth: 145,
      sortValue: (r) => toRecord(r).meta.company_industry,
      renderCell: (r) => toRecord(r).meta.company_industry || <span className="muted">—</span>,
    },
    {
      id: "tags",
      label: "Meta Tags",
      category: "Matching & Meta",
      description: "Source feed tags and categories",
      sortType: "number",
      defaultSortDir: "desc",
      minWidth: 185,
      sortValue: (r) => toRecord(r).meta.tags.length || null,
      csvValue: (r) => toRecord(r).meta.tags.join("; "),
      renderCell: (r) => {
        const tags = toRecord(r).meta.tags;
        if (!tags.length) return <span className="muted">—</span>;
        return (
          <div className="tag-list">
            {tags.slice(0, 4).map((t) => (
              <span key={t} className="tag">
                {t}
              </span>
            ))}
          </div>
        );
      },
    },
    {
      id: "description_word_count",
      label: "JD Words",
      category: "Matching & Meta",
      description: "Word length of job description",
      sortType: "number",
      defaultSortDir: "desc",
      minWidth: 95,
      sortValue: (r) => toRecord(r).meta.description_word_count,
      renderCell: (r) => (
        <span className="muted">{toRecord(r).meta.description_word_count}</span>
      ),
    },

    // TRACKER & ACTIVITY
    {
      id: "warm_contacts_count",
      label: "Network",
      category: "Tracker & Activity",
      description: "Warm LinkedIn contacts at this company",
      defaultVisible: true,
      sortType: "number",
      defaultSortDir: "desc",
      minWidth: 95,
      sortValue: (r) => toRecord(r).warmContactsCount,
      renderCell: (r) => {
        const cnt = toRecord(r).warmContactsCount;
        return cnt > 0 ? (
          <span className="pill pill-green">
            <Users size={12} /> {cnt}
          </span>
        ) : (
          <span className="muted">0</span>
        );
      },
    },
    {
      id: "application_status",
      label: "Stage",
      category: "Tracker & Activity",
      description: "Current application stage",
      defaultVisible: true,
      sortType: "number",
      defaultSortDir: "desc",
      minWidth: 145,
      sortValue: (r) => {
        const st = toRecord(r).applicationStatus;
        return st ? STATUS_RANK[st] ?? 0 : null;
      },
      csvValue: (r) => toRecord(r).applicationStatus || "",
      renderCell: (r) => {
        const rec = toRecord(r);
        if (renderTrackerCell) return renderTrackerCell(r, rec);
        return rec.applicationStatus ? (
          <span className="pill cap">{rec.applicationStatus}</span>
        ) : (
          <span className="muted">—</span>
        );
      },
    },
    {
      id: "artifacts_count",
      label: "Artifacts",
      category: "Tracker & Activity",
      description: "Tailored resume and cover letter status",
      sortType: "number",
      defaultSortDir: "desc",
      minWidth: 135,
      sortValue: (r) => toRecord(r).artifactsCount,
      csvValue: (r) => {
        const rec = toRecord(r);
        const parts: string[] = [];
        if (rec.hasTailoredResume) parts.push("Tailored CV");
        if (rec.hasCoverLetter) parts.push("Cover Letter");
        return parts.length ? parts.join(" + ") : String(rec.artifactsCount);
      },
      renderCell: (r) => {
        const rec = toRecord(r);
        if (rec.artifactsCount === 0) return <span className="muted">None</span>;
        return (
          <div className="tag-list">
            {rec.hasTailoredResume && <span className="tag tag-green">CV</span>}
            {rec.hasCoverLetter && <span className="tag tag-green">Letter</span>}
            {!rec.hasTailoredResume && !rec.hasCoverLetter && (
              <span className="tag">{rec.artifactsCount}</span>
            )}
          </div>
        );
      },
    },
    {
      id: "application_notes",
      label: "Notes",
      category: "Tracker & Activity",
      description: "Personal referral/interview notes",
      sortType: "string",
      defaultSortDir: "asc",
      minWidth: 200,
      sortValue: (r) => toRecord(r).applicationNotes || null,
      csvValue: (r) => toRecord(r).applicationNotes || "",
      renderCell: (r) => {
        const rec = toRecord(r);
        if (renderNotesCell) return renderNotesCell(r, rec);
        return rec.applicationNotes ? (
          <span className="muted">{rec.applicationNotes}</span>
        ) : (
          <span className="muted">—</span>
        );
      },
    },

    // DATES & IDs
    {
      id: "posted_at",
      label: "Posted Date",
      category: "Dates & IDs",
      description: "Original job board publish date",
      sortType: "date",
      defaultSortDir: "desc",
      minWidth: 115,
      sortValue: (r) => toRecord(r).postedAt,
      csvValue: (r) => toRecord(r).postedAt || "",
      renderCell: (r) => <span className="muted">{formatShortDate(toRecord(r).postedAt)}</span>,
    },
    {
      id: "created_at",
      label: "Fetched Date",
      category: "Dates & IDs",
      description: "Date the job was first fetched",
      sortType: "date",
      defaultSortDir: "desc",
      minWidth: 115,
      sortValue: (r) => toRecord(r).jobCreatedAt,
      csvValue: (r) => toRecord(r).jobCreatedAt || "",
      renderCell: (r) => (
        <span className="muted">{formatShortDate(toRecord(r).jobCreatedAt)}</span>
      ),
    },
    {
      id: "evaluated_at",
      label: "Rated Date",
      category: "Dates & IDs",
      description: "Timestamp of latest ATS evaluation",
      sortType: "date",
      defaultSortDir: "desc",
      minWidth: 115,
      sortValue: (r) => toRecord(r).latestEvaluation?.created_at || null,
      csvValue: (r) => toRecord(r).latestEvaluation?.created_at || "",
      renderCell: (r) => (
        <span className="muted">
          {formatShortDate(toRecord(r).latestEvaluation?.created_at)}
        </span>
      ),
    },
    {
      id: "applied_at",
      label: "Applied Date",
      category: "Dates & IDs",
      description: "Date marked as Applied",
      sortType: "date",
      defaultSortDir: "desc",
      minWidth: 115,
      sortValue: (r) => toRecord(r).appliedAt,
      csvValue: (r) => toRecord(r).appliedAt || "",
      renderCell: (r) => <span className="muted">{formatShortDate(toRecord(r).appliedAt)}</span>,
    },
    {
      id: "follow_up_at",
      label: "Follow-Up Date",
      category: "Dates & IDs",
      description: "Scheduled follow-up reminder date",
      sortType: "date",
      defaultSortDir: "asc",
      minWidth: 145,
      sortValue: (r) => toRecord(r).followUpAt,
      csvValue: (r) => toRecord(r).followUpAt || "",
      renderCell: (r) => {
        const rec = toRecord(r);
        if (renderFollowUpCell) return renderFollowUpCell(r, rec);
        if (!rec.followUpAt) return <span className="muted">—</span>;
        const overdue = isOverdueDate(rec.followUpAt);
        return (
          <span className={overdue ? "pill pill-red" : "pill"}>
            {formatShortDate(rec.followUpAt)}
          </span>
        );
      },
    },
    {
      id: "updated_at",
      label: "Tracker Updated",
      category: "Dates & IDs",
      description: "Last tracker update timestamp",
      sortType: "date",
      defaultSortDir: "desc",
      minWidth: 120,
      sortValue: (r) => toRecord(r).applicationUpdatedAt,
      csvValue: (r) => toRecord(r).applicationUpdatedAt || "",
      renderCell: (r) => (
        <span className="muted">{formatShortDate(toRecord(r).applicationUpdatedAt)}</span>
      ),
    },
    {
      id: "pipeline_run_id",
      label: "Run #",
      category: "Dates & IDs",
      description: "Pipeline run ID that ingested this job",
      sortType: "number",
      defaultSortDir: "desc",
      minWidth: 80,
      sortValue: (r) => toRecord(r).pipelineRunId,
      renderCell: (r) => {
        const rid = toRecord(r).pipelineRunId;
        return rid ? <span className="muted">#{rid}</span> : <span className="muted">—</span>;
      },
    },
    {
      id: "job_id",
      label: "Job ID",
      category: "Dates & IDs",
      description: "Internal job ID",
      sortType: "number",
      defaultSortDir: "desc",
      minWidth: 80,
      sortValue: (r) => toRecord(r).jobId,
      renderCell: (r) => <span className="muted">#{toRecord(r).jobId}</span>,
    },
    {
      id: "external_id",
      label: "External ID",
      category: "Dates & IDs",
      description: "Upstream platform posting ID",
      sortType: "string",
      defaultSortDir: "asc",
      minWidth: 130,
      sortValue: (r) => toRecord(r).externalId,
      renderCell: (r) => (
        <code className="muted" style={{ fontSize: "0.75rem" }}>
          {toRecord(r).externalId || "—"}
        </code>
      ),
    },
  ];

  return cols;
}
