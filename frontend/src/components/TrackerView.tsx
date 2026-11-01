import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Check,
  Download,
  Edit3,
  ExternalLink,
  KanbanSquare,
  RefreshCw,
  SearchX,
  X,
} from "lucide-react";
import { api } from "../api/client";
import type { ApplicationStatus, ApplicationWithJob } from "../types";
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
  formatShortDate,
  isOverdueDate,
  matchesUnifiedFilters,
  sortRows,
  useDynamicTable,
} from "./dynamicTable";
import type { ColumnDef, NormalizedJobRecord, SavedTableView, UnifiedJobFilters } from "./dynamicTable";

interface TrackerViewProps {
  onSelectJob: (jobId: number) => void;
}

function toNormalizedRecord(row: ApplicationWithJob): NormalizedJobRecord {
  return {
    jobId: row.application.job_id,
    externalId: row.external_id,
    pipelineRunId: row.pipeline_run_id,
    title: row.job_title,
    company: row.company,
    source: row.source || "",
    location: row.location,
    isRemote: row.is_remote,
    isManual: row.is_manual,
    salaryText: row.salary_text,
    url: row.job_url,
    postedAt: row.posted_at,
    jobCreatedAt: row.job_created_at,
    latestEvaluation: row.latest_evaluation,
    applicationStatus: row.application.status,
    applicationNotes: row.application.notes,
    appliedAt: row.application.applied_at,
    followUpAt: row.application.follow_up_at,
    applicationUpdatedAt: row.application.updated_at,
    applicationCreatedAt: row.application.created_at,
    warmContactsCount: row.warm_contacts_count,
    artifactsCount: row.artifacts_count,
    hasTailoredResume: row.has_tailored_resume,
    hasCoverLetter: row.has_cover_letter,
    matchScore: row.match_score,
    matchStatus: row.match_status,
    matchedSkills: row.matched_skills || [],
    matchedRoleTerms: row.matched_role_terms || [],
    meta: row.meta || {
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

const TRACKER_PRESETS: SavedTableView<UnifiedJobFilters>[] = [
  {
    id: "tracker_overview",
    name: "Overview",
    description: "Role, Company, Score, Stage, Source, Network, Follow-Up, Updated, Notes",
    builtIn: true,
    columns: [
      "title",
      "company",
      "overall_score",
      "application_status",
      "source",
      "warm_contacts_count",
      "follow_up_at",
      "updated_at",
      "application_notes",
    ],
    sort: { columnId: "updated_at", direction: "desc" },
    density: "comfortable",
  },
  {
    id: "tracker_followup",
    name: "Follow-ups",
    description: "Manage applied roles, overdue follow-ups, warm referrals & notes",
    builtIn: true,
    columns: [
      "follow_up_at",
      "applied_at",
      "application_status",
      "title",
      "company",
      "warm_contacts_count",
      "artifacts_count",
      "application_notes",
    ],
    sort: { columnId: "follow_up_at", direction: "asc" },
    density: "comfortable",
  },
  {
    id: "tracker_ats",
    name: "Scores",
    description: "Compare ATS overall & sub-scores alongside pipeline progression",
    builtIn: true,
    columns: [
      "overall_score",
      "recommendation",
      "application_status",
      "title",
      "company",
      "ats_keyword_score",
      "skills_match_score",
      "experience_match_score",
      "missing_keywords",
      "model_used",
    ],
    sort: { columnId: "overall_score", direction: "desc" },
    density: "comfortable",
  },
  {
    id: "tracker_meta",
    name: "Details",
    description: "Compensation, work mode, location, employment type, level, and tags",
    builtIn: true,
    columns: [
      "title",
      "company",
      "application_status",
      "salary",
      "is_remote",
      "location",
      "job_type",
      "job_level",
      "department",
      "tags",
      "posted_at",
    ],
    sort: { columnId: "salary", direction: "desc" },
    density: "compact",
  },
];

export function TrackerView({ onSelectJob }: TrackerViewProps) {
  const [items, setItems] = useState<ApplicationWithJob[]>([]);
  const [filters, setFilters] = useState<UnifiedJobFilters>(DEFAULT_JOB_FILTERS);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [editingNotesJobId, setEditingNotesJobId] = useState<number | null>(null);
  const [notesDraft, setNotesDraft] = useState("");
  const [editingFollowUpJobId, setEditingFollowUpJobId] = useState<number | null>(null);
  const [followUpDraft, setFollowUpDraft] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setItems(await api.listApplications());
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const handleStageUpdate = useCallback(
    async (jobId: number, status: ApplicationStatus) => {
      setError(null);
      try {
        await api.updateApplication(jobId, { status });
        await load();
      } catch (err) {
        setError(err instanceof Error ? err.message : String(err));
      }
    },
    [load]
  );

  const handleSaveNotes = useCallback(
    async (row: ApplicationWithJob) => {
      setError(null);
      try {
        await api.updateApplication(row.application.job_id, {
          status: row.application.status,
          notes: notesDraft,
        });
        setEditingNotesJobId(null);
        await load();
      } catch (err) {
        setError(err instanceof Error ? err.message : String(err));
      }
    },
    [load, notesDraft]
  );

  const handleSaveFollowUp = useCallback(
    async (row: ApplicationWithJob, dateVal: string) => {
      setError(null);
      try {
        await api.updateApplication(row.application.job_id, {
          status: row.application.status,
          follow_up_at: dateVal ? new Date(`${dateVal}T09:00:00`).toISOString() : null,
        });
        setEditingFollowUpJobId(null);
        await load();
      } catch (err) {
        setError(err instanceof Error ? err.message : String(err));
      }
    },
    [load]
  );

  const columns: ColumnDef<ApplicationWithJob>[] = useMemo(() => {
    const shared = buildAllJobColumns<ApplicationWithJob>({
      toRecord: toNormalizedRecord,
      onSelectJob,
      renderTrackerCell: (row) => (
        <select
          className="select select-sm"
          style={{ width: 132 }}
          value={row.application.status}
          onChange={(e) =>
            handleStageUpdate(row.application.job_id, e.target.value as ApplicationStatus)
          }
        >
          {STATUS_OPTIONS.map((st) => (
            <option key={st} value={st}>
              {titleCase(st)}
            </option>
          ))}
        </select>
      ),
      renderNotesCell: (row) => {
        const isEditing = editingNotesJobId === row.application.job_id;
        if (isEditing) {
          return (
            <div className="row row-nowrap" style={{ gap: 4 }}>
              <input
                className="input input-sm"
                style={{ minWidth: 170 }}
                value={notesDraft}
                onChange={(e) => setNotesDraft(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") handleSaveNotes(row);
                  if (e.key === "Escape") setEditingNotesJobId(null);
                }}
                autoFocus
              />
              <button
                type="button"
                className="btn btn-sm btn-primary btn-icon"
                onClick={() => handleSaveNotes(row)}
                title="Save notes"
                aria-label="Save notes"
              >
                <Check size={13} />
              </button>
              <button
                type="button"
                className="btn btn-sm btn-ghost btn-icon"
                onClick={() => setEditingNotesJobId(null)}
                aria-label="Cancel"
              >
                <X size={13} />
              </button>
            </div>
          );
        }
        return (
          <div className="row row-nowrap row-between" style={{ gap: 6 }}>
            <span
              className={row.application.notes ? "muted small" : "subtle"}
              title={row.application.notes || undefined}
            >
              {row.application.notes || "—"}
            </span>
            <button
              type="button"
              className="dt-mini-btn"
              title="Edit notes"
              aria-label="Edit notes"
              onClick={() => {
                setEditingNotesJobId(row.application.job_id);
                setNotesDraft(row.application.notes || "");
              }}
            >
              <Edit3 size={11} />
            </button>
          </div>
        );
      },
      renderFollowUpCell: (row) => {
        const isEditing = editingFollowUpJobId === row.application.job_id;
        const currentIso = row.application.follow_up_at;
        if (isEditing) {
          return (
            <div className="row row-nowrap" style={{ gap: 4 }}>
              <input
                type="date"
                className="input input-sm"
                style={{ width: 140 }}
                value={followUpDraft}
                onChange={(e) => setFollowUpDraft(e.target.value)}
              />
              <button
                type="button"
                className="btn btn-sm btn-primary btn-icon"
                onClick={() => handleSaveFollowUp(row, followUpDraft)}
                title="Save follow-up date"
                aria-label="Save follow-up date"
              >
                <Check size={13} />
              </button>
              <button
                type="button"
                className="btn btn-sm btn-ghost btn-icon"
                onClick={() => handleSaveFollowUp(row, "")}
                title="Clear follow-up date"
                aria-label="Clear follow-up date"
              >
                <X size={13} />
              </button>
            </div>
          );
        }
        const overdue = isOverdueDate(currentIso);
        return (
          <button
            type="button"
            className={`pill ${overdue ? "pill-red" : ""}`}
            title={overdue ? "Overdue — click to change" : "Set follow-up date"}
            onClick={() => {
              setEditingFollowUpJobId(row.application.job_id);
              setFollowUpDraft(currentIso ? currentIso.slice(0, 10) : "");
            }}
          >
            {currentIso ? formatShortDate(currentIso) : "Set date"}
          </button>
        );
      },
    });

    shared.push({
      id: "app_created_at",
      label: "Tracked Since",
      category: "Dates & IDs",
      description: "Date first added to application tracker",
      sortType: "date",
      defaultSortDir: "desc",
      minWidth: 115,
      sortValue: (r) => r.application.created_at,
      csvValue: (r) => r.application.created_at,
      renderCell: (r) => (
        <span className="muted">{formatShortDate(r.application.created_at)}</span>
      ),
    });

    return shared;
  }, [
    editingFollowUpJobId,
    editingNotesJobId,
    followUpDraft,
    handleSaveFollowUp,
    handleSaveNotes,
    handleStageUpdate,
    notesDraft,
    onSelectJob,
  ]);

  const table = useDynamicTable<ApplicationWithJob, UnifiedJobFilters>({
    storageKey: "jsp_tracker_table_v1",
    columns,
    presets: TRACKER_PRESETS,
    defaultSort: { columnId: "updated_at", direction: "desc" },
  });

  const normalizedPairs = useMemo(
    () => items.map((raw) => ({ raw, rec: toNormalizedRecord(raw) })),
    [items]
  );

  const facets = useMemo(
    () => collectFacetOptions(normalizedPairs.map((p) => p.rec)),
    [normalizedPairs]
  );

  const stageCounts = useMemo(
    () =>
      STATUS_OPTIONS.reduce<Record<string, number>>((acc, st) => {
        acc[st] = items.filter((i) => i.application.status === st).length;
        return acc;
      }, {}),
    [items]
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

  return (
    <>
      <header className="page-header">
        <div>
          <h1 className="page-title">Tracker</h1>
          <p className="page-subtitle">
            {items.length} tracked · {stageCounts.applied || 0} applied ·{" "}
            {stageCounts.interviewing || 0} interviewing
          </p>
        </div>
        <div className="row">
          <button type="button" className="btn" onClick={load} disabled={loading}>
            <RefreshCw size={14} className={loading ? "spin" : ""} />
            Refresh
          </button>
          <a href="/api/applications/export.csv" className="btn">
            <Download size={14} />
            Export all
          </a>
        </div>
      </header>

      {error && <ErrorBanner message={error} onClose={() => setError(null)} />}

      <div className="tabs">
        <button
          type="button"
          className={`tab ${filters.appStatus === "" ? "active" : ""}`}
          onClick={() => setFilters((p) => ({ ...p, appStatus: "" }))}
        >
          All
          <span className="tab-count">{items.length}</span>
        </button>
        {STATUS_OPTIONS.map((st) => (
          <button
            key={st}
            type="button"
            className={`tab ${filters.appStatus === st ? "active" : ""}`}
            onClick={() => setFilters((p) => ({ ...p, appStatus: p.appStatus === st ? "" : st }))}
          >
            {titleCase(st)}
            {(stageCounts[st] || 0) > 0 && <span className="tab-count">{stageCounts[st]}</span>}
          </button>
        ))}
      </div>

      <DynamicTableToolbar
        columns={columns}
        visibleColumnIds={table.visibleColumnIds}
        sort={table.sort}
        density={table.density}
        savedViews={table.savedViews}
        activeViewId={table.activeViewId}
        totalRows={items.length}
        filteredRows={sortedRows.length}
        filtersOpen={filtersOpen}
        activeFilterCount={activeFilterCount}
        rowNoun="applications"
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
          exportVisibleCsv("tracker-view.csv", sortedRows, table.visibleColumnDefs)
        }
      />

      <JobFiltersPanel
        filters={filters}
        facets={facets}
        filtersOpen={filtersOpen}
        hideAppStatusFilter
        isTrackerMode
        onChange={setFilters}
      />

      <div className="card card-flush">
        <DynamicDataTable
          rows={sortedRows}
          rowKey={(row) => row.application.id}
          columns={table.visibleColumnDefs}
          sort={table.sort}
          density={table.density}
          onToggleSort={table.toggleSort}
          actionsLabel=""
          emptyState={
            items.length === 0 ? (
              <EmptyState icon={<KanbanSquare size={20} />} title="Nothing tracked yet">
                Set a stage on any job and it will show up here.
              </EmptyState>
            ) : (
              <EmptyState icon={<SearchX size={20} />} title="No results">
                No applications match the current filters.
              </EmptyState>
            )
          }
          renderActions={(row) => (
            <div className="cell-actions">
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => onSelectJob(row.application.job_id)}
              >
                Open
              </button>
              <a
                href={row.job_url}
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
