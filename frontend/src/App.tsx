import { useCallback, useEffect, useRef, useState } from "react";
import { X } from "lucide-react";
import { api } from "./api/client";
import { Sidebar, type NavTab, type Theme } from "./components/Sidebar";
import { JobDetailDrawer } from "./components/JobDetailDrawer";
import { JobsAtsView } from "./components/JobsAtsView";
import { NetworkAndSkillsView } from "./components/NetworkAndSkillsView";
import { PipelineWorkbench } from "./components/PipelineWorkbench";
import { ProvidersModal } from "./components/ProvidersModal";
import { TrackerView } from "./components/TrackerView";
import type {
  CandidateProfile,
  HealthResponse,
  JobListItem,
  JobsCountsResponse,
  PipelineRun,
  SearchProfile,
} from "./types";

export default function App() {
  const [activeTab, setActiveTab] = useState<NavTab>("pipeline");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [candidate, setCandidate] = useState<CandidateProfile | null>(null);
  const [searchProfile, setSearchProfile] = useState<SearchProfile | null>(null);
  const [jobScope, setJobScope] = useState<"matched" | "all_cached">("matched");
  const [jobs, setJobs] = useState<JobListItem[]>([]);
  const [jobsCounts, setJobsCounts] = useState<JobsCountsResponse>({
    matched_count: 0,
    evaluated_count: 0,
    archived_total: 0,
  });
  const [runs, setRuns] = useState<PipelineRun[]>([]);
  const [activeRun, setActiveRun] = useState<PipelineRun | null>(null);
  const [selectedJobId, setSelectedJobId] = useState<number | null>(null);
  const [providersOpen, setProvidersOpen] = useState(false);
  const [theme, setTheme] = useState<Theme>(() =>
    localStorage.getItem("jsp_theme") === "light" ? "light" : "dark"
  );

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem("jsp_theme", theme);
  }, [theme]);

  const lastProgressKeyRef = useRef<string>("");

  const refreshJobs = useCallback(
    async (scopeOverride?: "matched" | "all_cached") => {
      const targetScope = scopeOverride ?? jobScope;
      const [j, counts] = await Promise.all([
        api.listJobs({ scope: targetScope }).catch(() => []),
        api.getJobsCounts().catch(() => ({
          matched_count: 0,
          evaluated_count: 0,
          archived_total: 0,
        })),
      ]);
      setJobs(j);
      setJobsCounts(counts);
    },
    [jobScope]
  );

  const refreshAll = useCallback(async () => {
    const [h, c, sp, j, counts, r] = await Promise.all([
      api.getHealth().catch(() => null),
      api.getCandidateProfile().catch(() => null),
      api.getSearchProfile().catch(() => null),
      api.listJobs({ scope: jobScope }).catch(() => []),
      api.getJobsCounts().catch(() => ({
        matched_count: 0,
        evaluated_count: 0,
        archived_total: 0,
      })),
      api.listPipelineRuns().catch(() => []),
    ]);
    if (h) setHealth(h);
    setCandidate(c);
    setSearchProfile(sp);
    setJobs(j);
    setJobsCounts(counts);
    setRuns(r);
    if (r.length > 0) {
      setActiveRun((prev) => {
        if (!prev) return r[0];
        return r.find((item) => item.id === prev.id) || r[0];
      });
    }
  }, [jobScope]);

  useEffect(() => {
    refreshAll();
  }, [refreshAll]);

  useEffect(() => {
    refreshJobs(jobScope);
  }, [jobScope, refreshJobs]);

  // Live SSE streaming for active runs so newly rated jobs appear immediately across tabs
  const activeRunId = activeRun?.id;
  const isRunLive = Boolean(activeRun && ["pending", "running"].includes(activeRun.status));

  useEffect(() => {
    if (!activeRunId || !isRunLive) return;

    let es: EventSource | null = null;
    let fallbackTimer: number | null = null;

    const handleSnapshot = (latest: PipelineRun) => {
      setActiveRun(latest);
      setRuns((prev) => [latest, ...prev.filter((r) => r.id !== latest.id)]);

      const key = `${latest.stats.matched ?? 0}:${latest.stats.evaluated ?? 0}:${latest.stats.deduped_new ?? 0}:${latest.status}`;
      if (key !== lastProgressKeyRef.current) {
        lastProgressKeyRef.current = key;
        refreshJobs();
      }
      if (!["pending", "running"].includes(latest.status)) {
        refreshAll();
      }
    };

    try {
      es = new EventSource(`/api/pipeline/runs/${activeRunId}/stream`);
      es.onmessage = (evt) => {
        try {
          handleSnapshot(JSON.parse(evt.data) as PipelineRun);
        } catch {
          // ignore malformed SSE chunk
        }
      };
      es.onerror = () => {
        es?.close();
        es = null;
        if (!fallbackTimer) {
          fallbackTimer = window.setInterval(async () => {
            try {
              const latest = await api.getPipelineRun(activeRunId);
              handleSnapshot(latest);
              if (!["pending", "running"].includes(latest.status) && fallbackTimer) {
                window.clearInterval(fallbackTimer);
                fallbackTimer = null;
              }
            } catch {
              // ignore transient polling errors
            }
          }, 1200);
        }
      };
    } catch {
      fallbackTimer = window.setInterval(async () => {
        try {
          const latest = await api.getPipelineRun(activeRunId);
          handleSnapshot(latest);
        } catch {
          // ignore
        }
      }, 1200);
    }

    return () => {
      es?.close();
      if (fallbackTimer) window.clearInterval(fallbackTimer);
    };
  }, [activeRunId, isRunLive, refreshAll, refreshJobs]);

  const handleRunStarted = (run: PipelineRun) => {
    lastProgressKeyRef.current = "";
    setActiveRun(run);
    setRuns((prev) => [run, ...prev.filter((r) => r.id !== run.id)]);
  };

  const handleCancelRun = async () => {
    if (!activeRun) return;
    await api.cancelPipelineRun(activeRun.id).catch(() => {});
  };

  const providerReady = Boolean(health?.provider_ready ?? health?.gemini_configured);
  const activeProviderLabel = health
    ? `${health.active_provider_name} (${health.active_model})`
    : "AI provider";

  const matchedCount = activeRun?.stats.matched ?? activeRun?.stats.selected_for_ats ?? 0;
  const evaluatedCount = activeRun?.stats.evaluated ?? 0;
  const progressPct =
    matchedCount > 0 ? Math.min(100, Math.round((evaluatedCount / matchedCount) * 100)) : 0;

  return (
    <div className="app">
      <Sidebar
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        health={health}
        onOpenProviders={() => setProvidersOpen(true)}
        jobsCount={jobsCounts.matched_count}
        runLive={isRunLive}
        theme={theme}
        onToggleTheme={() => setTheme((t) => (t === "dark" ? "light" : "dark"))}
      />

      <main className="main">
        <div className="main-inner">
          {isRunLive && activeRun && activeTab !== "pipeline" && (
            <div className="run-banner">
              <span className="dot dot-blue dot-pulse" />
              <div className="run-banner-main">
                <div className="run-banner-title">
                  <strong>Run #{activeRun.id}</strong>
                  <span className="muted cap">{activeRun.current_stage || "Running"}</span>
                  <span className="subtle tabular" style={{ marginLeft: "auto" }}>
                    {matchedCount > 0
                      ? `${evaluatedCount} of ${matchedCount} rated`
                      : `${activeRun.stats.fetched ?? 0} fetched`}
                  </span>
                </div>
                <div className="bar-track">
                  <div
                    className={`bar-fill ${matchedCount > 0 ? "" : "indeterminate"}`}
                    style={{ width: `${Math.max(4, progressPct)}%` }}
                  />
                </div>
              </div>
              {activeTab !== "jobs" && (
                <button type="button" className="btn btn-sm" onClick={() => setActiveTab("jobs")}>
                  View jobs
                </button>
              )}
              <button
                type="button"
                className="btn btn-sm btn-ghost btn-icon"
                onClick={handleCancelRun}
                title="Cancel run"
                aria-label="Cancel run"
              >
                <X size={14} />
              </button>
            </div>
          )}

          {activeTab === "pipeline" && (
            <PipelineWorkbench
              candidate={candidate}
              searchProfile={searchProfile}
              providerReady={providerReady}
              activeProviderLabel={activeProviderLabel}
              detectedProvidersCount={health?.detected_providers_count ?? 0}
              runs={runs}
              activeRun={activeRun}
              onSelectActiveRun={setActiveRun}
              onRunStarted={handleRunStarted}
              onCancelRun={handleCancelRun}
              onProfileChange={refreshAll}
              onOpenJobsTab={() => setActiveTab("jobs")}
              onInspectJob={(id) => setSelectedJobId(id)}
              onOpenProviders={() => setProvidersOpen(true)}
            />
          )}

          {activeTab === "jobs" && (
            <JobsAtsView
              jobs={jobs}
              scope={jobScope}
              counts={jobsCounts}
              onChangeScope={setJobScope}
              onRefresh={() => refreshJobs()}
              onSelectJob={(id) => setSelectedJobId(id)}
              onGoToPipeline={() => setActiveTab("pipeline")}
            />
          )}

          {activeTab === "tracker" && <TrackerView onSelectJob={(id) => setSelectedJobId(id)} />}

          {activeTab === "network" && (
            <NetworkAndSkillsView onSelectJob={(id) => setSelectedJobId(id)} />
          )}
        </div>
      </main>

      <JobDetailDrawer
        jobId={selectedJobId}
        onClose={() => setSelectedJobId(null)}
        onChanged={refreshAll}
      />

      <ProvidersModal
        open={providersOpen}
        onClose={() => setProvidersOpen(false)}
        onUpdated={refreshAll}
      />
    </div>
  );
}
