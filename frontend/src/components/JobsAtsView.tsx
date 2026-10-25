import { useCallback, useMemo, useState } from "react";
import { Briefcase, ExternalLink, Loader2, RefreshCw, SearchX, Sparkles } from "lucide-react";
import { api } from "../api/client";
import type { ApplicationStatus, JobListItem, JobsCountsResponse } from "../types";
import { EmptyState, ErrorBanner, titleCase } from "./ui";
import {
  DEFAULT_JOB_FILTERS,
  DynamicDataTable,
  DynamicTableToolbar,
  JobFiltersPanel,
  STATUS_OPTIONS,
  buildAllJobColumns,
  collectFacetOptions,
  countActiveFilters,
  exportVisibleCsv,
  matchesUnifiedFilters,
  sortRows,
  useDynamicTable,
} from "./dynamicTable";
import type { NormalizedJobRecord, SavedTableView, UnifiedJobFilters } from "./dynamicTable";

interface JobsAtsViewProps {
  jobs: JobListItem[];
  scope: "matched" | "all_cached";
  counts: JobsCountsResponse;
  onChangeScope: (scope: "matched" | "all_cached") => void;
  onRefresh: () => void;
  onSelectJob: (jobId: number) => void;
  onGoToPipeline: () => void;
}

function toNormalizedRecord(j: JobListItem): NormalizedJobRecord {
  return {
    jobId: j.id,
    externalId: j.external_id,
    pipelineRunId: j.pipeline_run_id,
    title: j.title,
    company: j.company,
    source: j.source,
    location: j.location,
    isRemote: j.is_remote,
    isManual: j.is_manual,
    salaryText: j.salary_text,
    url: j.url,
    postedAt: j.posted_at,
    jobCreatedAt: j.created_at,
    latestEvaluation: j.latest_evaluation,
    applicationStatus: j.application_status,
    applicationNotes: j.application_notes,
    appliedAt: j.applied_at,
    followUpAt: j.follow_up_at,
    applicationUpdatedAt: j.application_updated_at,
    applicationCreatedAt: null,
    warmContactsCount: j.warm_contacts_count,
    artifactsCount: j.artifacts_count,
    hasTailoredResume: j.has_tailored_resume,
    hasCoverLetter: j.has_cover_letter,
    matchScore: j.match_score,
    matchStatus: j.match_status,
    matchedSkills: j.matched_skills || [],
    matchedRoleTerms: j.matched_role_terms || [],
    meta: j.meta || {
      job_type: null,
      job_level: null,
      department: null,
      tags: [],
      company_industry: null,
      description_word_count: 0,
      salary_estimate_annual: null,
    },
  };
}

const PRESET_VIEWS: SavedTableView<UnifiedJobFilters>[] = [
  {
    id: "jobs_standard",
    name: "Overview",
    description: "Core role, ATS score, breakdown, verdict, contacts, and stage",
    builtIn: true,
    columns: [
      "overall_score",
      "title",
      "company",
      "source",
      "ats_breakdown",
      "recommendation",
      "warm_contacts_count",
      "application_status",
    ],
    sort: { columnId: "overall_score", direction: "desc" },
    density: "comfortable",
  },
  {
    id: "jobs_ats_deep",
    name: "Scores",
    description: "Compare Keyword, Skills, Experience, Readability, Gaps, and AI Model",
    builtIn: true,
    columns: [
      "overall_score",
      "title",
      "company",
      "ats_keyword_score",
      "skills_match_score",
      "experience_match_score",
      "ats_readability_score",
      "matched_keywords",
      "missing_keywords",
      "gaps_count",
      "model_used",
    ],
    sort: { columnId: "overall_score", direction: "desc" },
    density: "comfortable",
  },
  {
    id: "jobs_meta_sources",
    name: "Details",
    description: "Work mode, location, salary, job type, seniority, department, tags, dates",
    builtIn: true,
    columns: [
      "title",
      "company",
      "source",
      "is_remote",
      "location",
      "salary",
      "job_type",
      "job_level",
      "department",
      "tags",
      "posted_at",
      "created_at",
    ],
    sort: { columnId: "posted_at", direction: "desc" },
    density: "comfortable",
  },
  {
    id: "jobs_shortlist",
    name: "Shortlist",
    description: "High-leverage shortlist with pre-match, network contacts, artifacts & notes",
    builtIn: true,
    columns: [
      "overall_score",
      "recommendation",
      "title",
      "company",
      "match_score",
      "matched_skills",
      "warm_contacts_count",
      "artifacts_count",
      "application_status",
      "application_notes",
    ],
    sort: { columnId: "overall_score", direction: "desc" },
    density: "compact",
  },
];

export function JobsAtsView({
  jobs,
  scope,
  counts,
  onChangeScope,
  onRefresh,
  onSelectJob,
  onGoToPipeline,
}: JobsAtsViewProps) {
  const [filters, setFilters] = useState<UnifiedJobFilters>(DEFAULT_JOB_FILTERS);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [evaluatingId, setEvaluatingId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleQuickEvaluate = useCallback(
    async (jobId: number) => {
      setEvaluatingId(jobId);
      setError(null);
      try {
        await api.evaluateJobATS(jobId);
        onRefresh();
      } catch (err) {
        setError(err instanceof Error ? err.message : String(err));
      } finally {
        setEvaluatingId(null);
      }
    },
    [onRefresh]
  );

  const handleStatusChange = useCallback(
    async (jobId: number, status: ApplicationStatus) => {
      try {
        await api.updateApplication(jobId, { status });
        onRefresh();
      } catch (err) {
        setError(err instanceof Error ? err.message : String(err));
      }
    },
    [onRefresh]
  );

  const columns = useMemo(
    () =>
      buildAllJobColumns<JobListItem>({
        toRecord: toNormalizedRecord,
        onSelectJob,
        renderTrackerCell: (job) => (
          <select
            className="select select-sm"
            style={{ width: 132 }}
            value={job.application_status || "discovered"}
            onChange={(e) =>
              handleStatusChange(job.id, e.target.value as ApplicationStatus)
            }
          >
            {STATUS_OPTIONS.map((st) => (
              <option key={st} value={st}>
                {titleCase(st)}
              </option>
            ))}
          </select>
        ),
      }),
    [handleStatusChange, onSelectJob]
  );

  const table = useDynamicTable<JobListItem, UnifiedJobFilters>({
    storageKey: "jsp_jobs_table_v1",
    columns,
    presets: PRESET_VIEWS,
    defaultSort: { columnId: "overall_score", direction: "desc" },
  });

  const normalizedPairs = useMemo(
    () => jobs.map((raw) => ({ raw, rec: toNormalizedRecord(raw) })),
    [jobs]
  );

  const facets = useMemo(
    () => collectFacetOptions(normalizedPairs.map((p) => p.rec)),
    [normalizedPairs]
  );

  const filteredRows = useMemo(
    () => normalizedPairs.filter((p) => matchesUnifiedFilters(p.rec, filters)).map((p) => p.raw),
    [filters, normalizedPairs]
  );

  const sortedRows = useMemo(
    () => sortRows(filteredRows, columns, table.sort),
    [columns, filteredRows, table.sort]
  );

  const activeFilterCount = useMemo(() => countActiveFilters(filters), [filters]);

  function handleApplyView(viewId: string) {
    const savedFilters = table.applyView(viewId);
    if (savedFilters) {
      setFilters({ ...DEFAULT_JOB_FILTERS, ...savedFilters });
    }
  }

  const emptyState =
    jobs.length === 0 ? (
      scope === "matched" ? (
        counts.archived_total > 0 ? (
          <EmptyState icon={<Briefcase size={20} />} title="No matched jobs">
            Nothing matched your current criteria. {counts.archived_total} fetched jobs are in the
            Archive.
          </EmptyState>
        ) : (
          <EmptyState
            icon={<Briefcase size={20} />}
            title="No jobs yet"
            action={
              <button type="button" className="btn btn-sm" onClick={onGoToPipeline}>
                Go to pipeline
              </button>
            }
          >
            Run the pipeline to fetch and rate jobs against your resume.
          </EmptyState>
        )
      ) : (
        <EmptyState icon={<Briefcase size={20} />} title="Archive is empty">
          Every job fetched by a run is kept here.
        </EmptyState>
      )
    ) : (
      <EmptyState icon={<SearchX size={20} />} title="No results">
        No jobs match the current filters.
      </EmptyState>
    );

  return (
    <>
      <header className="page-header">
        <div>
          <h1 className="page-title">Jobs</h1>
          <p className="page-subtitle">
            {counts.matched_count} matched · {counts.evaluated_count} rated ·{" "}
            {counts.archived_total} in archive
          </p>
        </div>
        <button type="button" className="btn" onClick={onRefresh}>
          <RefreshCw size={14} />
          Refresh
        </button>
      </header>

      <div className="tabs">
        <button
          type="button"
          className={`tab ${scope === "matched" ? "active" : ""}`}
          onClick={() => onChangeScope("matched")}
        >
          Matched
          <span className="tab-count">{counts.matched_count}</span>
        </button>
        <button
          type="button"
          className={`tab ${scope === "all_cached" ? "active" : ""}`}
          onClick={() => onChangeScope("all_cached")}
        >
          Archive
          <span className="tab-count">{counts.archived_total}</span>
        </button>
      </div>

      {error && <ErrorBanner message={error} onClose={() => setError(null)} />}

      <DynamicTableToolbar
        columns={columns}
        visibleColumnIds={table.visibleColumnIds}
        sort={table.sort}
        density={table.density}
        savedViews={table.savedViews}
        activeViewId={table.activeViewId}
        totalRows={jobs.length}
        filteredRows={sortedRows.length}
        filtersOpen={filtersOpen}
        activeFilterCount={activeFilterCount}
        onToggleFilters={() => setFiltersOpen((o) => !o)}
        onClearFilters={() => setFilters(DEFAULT_JOB_FILTERS)}
        onToggleSort={table.toggleSort}
        onToggleColumn={table.toggleColumn}
        onMoveColumn={table.moveColumn}
        onShowAllColumns={table.showAllColumns}
        onResetView={() => {
          table.resetView();
          setFilters(DEFAULT_JOB_FILTERS);
        }}
        onChangeDensity={table.setDensity}
        onApplyView={handleApplyView}
        onSaveCustomView={(name) => table.saveCustomView(name, filters)}
        onUpdateCustomView={(viewId) => table.updateCustomView(viewId, filters)}
        onDeleteCustomView={table.deleteCustomView}
        onExportCsv={() =>
          exportVisibleCsv(`jobs-${scope}-view.csv`, sortedRows, table.visibleColumnDefs)
        }
      />

      <JobFiltersPanel
        filters={filters}
        facets={facets}
        filtersOpen={filtersOpen}
        onChange={setFilters}
      />

      <div className="card card-flush">
        <DynamicDataTable
          rows={sortedRows}
          rowKey={(job) => job.id}
          columns={table.visibleColumnDefs}
          sort={table.sort}
          density={table.density}
          onToggleSort={table.toggleSort}
          actionsLabel=""
          emptyState={emptyState}
          renderActions={(job) => (
            <div className="cell-actions">
              {!job.latest_evaluation && (
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={() => handleQuickEvaluate(job.id)}
                  disabled={evaluatingId !== null}
                  title="Rate this job against your resume"
                >
                  {evaluatingId === job.id ? (
                    <Loader2 size={13} className="spin" />
                  ) : (
                    <Sparkles size={13} />
                  )}
                  Rate
                </button>
              )}
              <button type="button" className="btn btn-sm" onClick={() => onSelectJob(job.id)}>
                Open
              </button>
              <a
                href={job.url}
                target="_blank"
                rel="noreferrer"
                className="btn btn-sm btn-ghost btn-icon"
                title="Open original posting"
                aria-label="Open original posting"
              >
                <ExternalLink size={13} />
              </a>
            </div>
          )}
        />
      </div>
    </>
  );
}
