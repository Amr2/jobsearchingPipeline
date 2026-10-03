import type {
  ApplicationStatus,
  ApplicationWithJob,
  ATSEvaluation,
  CandidateProfile,
  GeminiSettings,
  GeminiTestResponse,
  HealthResponse,
  JobDetail,
  JobListItem,
  JobsCountsResponse,
  ManualJobPaste,
  NetworkContact,
  NetworkMatchItem,
  PipelineRun,
  PortedSkillInfo,
  ProviderInfo,
  ProvidersOverview,
  ProviderTestResponse,
  SearchProfile,
  SourcesConfig,
  TailoredArtifact,
} from "../types";

async function apiFetch<T>(url: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(url, init);
  if (!resp.ok) {
    let msg = `Request failed (${resp.status})`;
    try {
      const data = await resp.json();
      if (data?.detail) {
        msg = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail);
      }
    } catch {
      const txt = await resp.text().catch(() => "");
      if (txt) msg = txt;
    }
    throw new Error(msg);
  }
  return (await resp.json()) as T;
}

export const api = {
  getHealth: () => apiFetch<HealthResponse>("/api/health"),

  getProviders: () => apiFetch<ProvidersOverview>("/api/providers"),
  detectProviders: () => apiFetch<ProvidersOverview>("/api/providers/detect", { method: "POST" }),
  selectProvider: (payload: {
    provider_id: string;
    model: string;
    api_key?: string | null;
    base_url?: string | null;
    cli_path?: string | null;
  }) =>
    apiFetch<ProvidersOverview>("/api/providers/select", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  refreshProviderModels: (providerId: string) =>
    apiFetch<ProviderInfo>(`/api/providers/${providerId}/models/refresh`, { method: "POST" }),
  testProviderConnection: (payload?: { provider_id?: string; model?: string }) =>
    apiFetch<ProviderTestResponse>("/api/providers/test", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload ?? {}),
    }),

  getGeminiSettings: () => apiFetch<GeminiSettings>("/api/settings/gemini"),
  updateGeminiSettings: (api_key: string | null, model: string) =>
    apiFetch<GeminiSettings>("/api/settings/gemini", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ api_key, model }),
    }),
  testGeminiConnection: () =>
    apiFetch<GeminiTestResponse>("/api/settings/gemini/test", { method: "POST" }),

  getCandidateProfile: () => apiFetch<CandidateProfile | null>("/api/profiles/candidate"),
  saveCandidateProfile: (payload: {
    raw_cv_text: string;
    cv_format?: string | null;
    raw_cv_source?: string | null;
    work_history_notes?: string | null;
    full_name?: string | null;
    email?: string | null;
  }) =>
    apiFetch<CandidateProfile>("/api/profiles/candidate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  uploadCandidateCV: async (file: File, workHistoryNotes?: string) => {
    const form = new FormData();
    form.append("file", file);
    if (workHistoryNotes) {
      form.append("work_history_notes", workHistoryNotes);
    }
    return apiFetch<CandidateProfile>("/api/profiles/candidate/upload", {
      method: "POST",
      body: form,
    });
  },
  parseCandidateCV: (profileId: number) =>
    apiFetch<CandidateProfile>(`/api/profiles/candidate/${profileId}/parse`, {
      method: "POST",
    }),

  getSearchProfile: () => apiFetch<SearchProfile | null>("/api/profiles/search"),
  saveSearchProfile: (payload: {
    candidate_profile_id?: number;
    name: string;
    target_roles: string[];
    required_skills: string[];
    preferred_skills: string[];
    locations: string[];
    remote_preference: "any" | "remote" | "hybrid" | "onsite";
    excluded_keywords: string[];
    min_salary: number | null;
    max_jobs_to_evaluate: number;
    sources_config: SourcesConfig;
  }) =>
    apiFetch<SearchProfile>("/api/profiles/search", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  triggerPipelineRun: (payload: {
    candidate_profile_id?: number;
    search_profile_id?: number;
    manual_urls: string[];
    manual_jobs: ManualJobPaste[];
    extra_keywords: string[];
    max_jobs_to_evaluate?: number;
    concurrency?: number;
    include_cached_db_jobs?: boolean;
  }) =>
    apiFetch<PipelineRun>("/api/pipeline/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  listPipelineRuns: () => apiFetch<PipelineRun[]>("/api/pipeline/runs"),
  getPipelineRun: (runId: number) => apiFetch<PipelineRun>(`/api/pipeline/runs/${runId}`),
  cancelPipelineRun: (runId: number) =>
    apiFetch<{ cancelled: boolean }>(`/api/pipeline/runs/${runId}/cancel`, { method: "POST" }),

  getJobsCounts: () => apiFetch<JobsCountsResponse>("/api/jobs/counts"),
  listJobs: (params?: {
    scope?: "matched" | "all_cached";
    min_score?: number;
    max_score?: number;
    recommendation?: string;
    source?: string;
    q?: string;
    sort_by?: string;
    sort_dir?: "asc" | "desc";
    limit?: number;
  }) => {
    const qs = new URLSearchParams();
    if (params?.scope) qs.set("scope", params.scope);
    if (params?.min_score && params.min_score > 0) qs.set("min_score", String(params.min_score));
    if (params?.max_score !== undefined) qs.set("max_score", String(params.max_score));
    if (params?.recommendation) qs.set("recommendation", params.recommendation);
    if (params?.source) qs.set("source", params.source);
    if (params?.q) qs.set("q", params.q);
    if (params?.sort_by) qs.set("sort_by", params.sort_by);
    if (params?.sort_dir) qs.set("sort_dir", params.sort_dir);
    qs.set("limit", String(params?.limit ?? 1000));
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return apiFetch<JobListItem[]>(`/api/jobs${suffix}`);
  },
  getJobDetail: (jobId: number) => apiFetch<JobDetail>(`/api/jobs/${jobId}`),
  addManualJob: (payload: {
    url?: string;
    paste?: ManualJobPaste;
    evaluate_immediately: boolean;
  }) =>
    apiFetch<JobDetail>("/api/jobs/manual", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  evaluateJobATS: (jobId: number) =>
    apiFetch<ATSEvaluation>(`/api/jobs/${jobId}/evaluate`, { method: "POST" }),
  deleteJob: (jobId: number) =>
    apiFetch<{ deleted: boolean }>(`/api/jobs/${jobId}`, { method: "DELETE" }),

  tailorResume: (jobId: number, outputFormat: "auto" | "markdown" | "latex" = "auto") =>
    apiFetch<TailoredArtifact>(`/api/jobs/${jobId}/tailor-resume`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ output_format: outputFormat }),
    }),
  coverLetter: (jobId: number) =>
    apiFetch<TailoredArtifact>(`/api/jobs/${jobId}/cover-letter`, { method: "POST" }),

  listApplications: () => apiFetch<ApplicationWithJob[]>("/api/applications"),
  updateApplication: (
    jobId: number,
    payload: { status: ApplicationStatus; notes?: string | null; follow_up_at?: string | null }
  ) =>
    apiFetch(`/api/applications/${jobId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  listContacts: () => apiFetch<NetworkContact[]>("/api/network/contacts"),
  importContactsCSV: async (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return apiFetch<{ imported_count: number }>("/api/network/import-csv", {
      method: "POST",
      body: form,
    });
  },
  listNetworkMatches: () => apiFetch<NetworkMatchItem[]>("/api/network/matches"),

  listSkills: () => apiFetch<PortedSkillInfo[]>("/api/skills"),
};
