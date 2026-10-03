export interface HealthResponse {
  status: string;
  database: string;
  database_error: string | null;
  gemini_configured: boolean;
  gemini_model: string;
  active_provider: string;
  active_provider_name: string;
  active_model: string;
  provider_ready: boolean;
  detected_providers_count: number;
  skills_count: number;
}

export interface ProviderModelOption {
  id: string;
  label: string;
  family: string;
  tier: string;
  live_discovered: boolean;
}

export interface ProviderInfo {
  id: string;
  name: string;
  kind: "local_cli" | "local_service" | "cloud_api";
  detected: boolean;
  ready: boolean;
  status_text: string;
  auth_detail: string | null;
  executable_path: string | null;
  base_url: string | null;
  masked_key: string | null;
  install_hint: string;
  default_model: string;
  models: ProviderModelOption[];
}

export interface ProvidersOverview {
  active_provider_id: string;
  active_provider_name: string;
  active_model: string;
  active_ready: boolean;
  detected_count: number;
  providers: ProviderInfo[];
}

export interface ProviderTestResponse {
  ok: boolean;
  provider_id: string;
  model: string;
  latency_ms: number | null;
  message: string;
}

export interface GeminiSettings {
  configured: boolean;
  masked_key: string | null;
  model: string;
  source: string;
}

export interface GeminiTestResponse {
  ok: boolean;
  model: string;
  latency_ms: number | null;
  message: string;
}

export interface CandidateProfile {
  id: number;
  full_name: string | null;
  email: string | null;
  phone: string | null;
  location: string | null;
  raw_cv_text: string;
  cv_format: string;
  raw_cv_source: string | null;
  source_filename: string | null;
  parsed_cv_json: {
    full_name?: string;
    headline?: string;
    years_of_experience_estimate?: number;
    skills?: string[];
    roles?: Array<{ title: string; company: string; dates: string; highlights: string[] }>;
    education?: string[];
  } | null;
  work_history_notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface SourcesConfig {
  linkedin: boolean;
  indeed: boolean;
  glassdoor: boolean;
  zip_recruiter: boolean;
  google_jobs: boolean;
  bayt: boolean;
  country_indeed: string;
  hours_old: number;
  remotive: boolean;
  arbeitnow: boolean;
  remoteok: boolean;
  himalayas: boolean;
  jobicy: boolean;
  weworkremotely: boolean;
  themuse: boolean;
  greenhouse_boards: string[];
  lever_companies: string[];
  ashby_boards: string[];
  smartrecruiters_companies: string[];
  match_strictness: "strict" | "balanced";
  include_cached_db_jobs: boolean;
  concurrency: number;
}

export interface SearchProfile {
  id: number;
  candidate_profile_id: number;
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
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface ManualJobPaste {
  title: string;
  company: string;
  location?: string;
  is_remote: boolean;
  salary_text?: string;
  url?: string;
  description_text: string;
}

export interface StageLogItem {
  stage: string;
  status: string;
  detail: string;
  timestamp: string;
}

export interface PipelineRun {
  id: number;
  candidate_profile_id: number;
  search_profile_id: number;
  trigger_type: string;
  status: string;
  current_stage: string | null;
  stage_logs: StageLogItem[];
  stats: {
    fetched?: number;
    deduped_new?: number;
    deduped_existing?: number;
    cached_pool_checked?: number;
    matched?: number;
    prefiltered_out?: number;
    selected_for_ats?: number;
    evaluated?: number;
    network_matched_jobs?: number;
    source_counts?: Record<string, number>;
    recent_evaluated?: Array<{
      job_id: number;
      title: string;
      company: string;
      overall_score: number;
      recommendation: string;
    }>;
    errors?: string[];
  };
  error_message: string | null;
  started_at: string;
  finished_at: string | null;
}

export interface ATSEvaluation {
  id: number;
  pipeline_run_id: number | null;
  candidate_profile_id: number;
  job_id: number;
  overall_score: number;
  ats_keyword_score: number;
  skills_match_score: number;
  experience_match_score: number;
  ats_readability_score: number;
  recommendation: "strong_apply" | "apply" | "stretch" | "skip" | string;
  matched_keywords: string[];
  missing_keywords: string[];
  strengths: string[];
  gaps: string[];
  formatting_issues: string[];
  suggestions: string[];
  deterministic_checks: {
    word_count?: number;
    bullet_count?: number;
    quantified_metrics_count?: number;
    detected_sections?: string[];
    warnings?: string[];
    keyword_overlap_ratio?: number;
  };
  rationale: string;
  warm_contacts_count: number;
  model_used: string;
  created_at: string;
}

export interface TailoredArtifact {
  id: number;
  candidate_profile_id: number;
  job_id: number;
  ats_evaluation_id: number | null;
  artifact_type: "tailored_resume" | "cover_letter" | string;
  content_markdown: string;
  change_summary: string | null;
  metadata_json: Record<string, unknown> | null;
  model_used: string;
  created_at: string;
}

export type ApplicationStatus =
  | "discovered"
  | "shortlisted"
  | "tailored"
  | "applied"
  | "interviewing"
  | "offer"
  | "rejected";

export interface ApplicationRecord {
  id: number;
  candidate_profile_id: number;
  job_id: number;
  status: ApplicationStatus;
  notes: string | null;
  applied_at: string | null;
  follow_up_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface NetworkContact {
  id: number;
  candidate_profile_id: number;
  first_name: string;
  last_name: string;
  company: string;
  company_normalized: string;
  position: string | null;
  email: string | null;
  profile_url: string | null;
  connected_on: string | null;
  created_at: string;
}

export interface JobMetaSummary {
  job_type: string | null;
  job_level: string | null;
  department: string | null;
  tags: string[];
  company_industry: string | null;
  description_word_count: number;
  salary_estimate_annual: number | null;
}

export interface JobListItem {
  id: number;
  source: string;
  url: string;
  title: string;
  company: string;
  location: string | null;
  is_remote: boolean;
  salary_text: string | null;
  is_manual: boolean;
  posted_at: string | null;
  created_at: string;
  latest_evaluation: ATSEvaluation | null;
  application_status: ApplicationStatus | null;
  warm_contacts_count: number;
  artifacts_count: number;
  match_score: number | null;
  match_status: string | null;
  matched_skills: string[];
  pipeline_run_id: number | null;
  external_id: string | null;
  application_notes: string | null;
  applied_at: string | null;
  follow_up_at: string | null;
  application_updated_at: string | null;
  has_tailored_resume: boolean;
  has_cover_letter: boolean;
  matched_role_terms: string[];
  meta: JobMetaSummary;
}

export interface JobsCountsResponse {
  matched_count: number;
  evaluated_count: number;
  archived_total: number;
}

export interface JobDetail {
  id: number;
  pipeline_run_id: number | null;
  source: string;
  external_id: string | null;
  url: string;
  canonical_url: string;
  title: string;
  company: string;
  location: string | null;
  is_remote: boolean;
  salary_text: string | null;
  description_text: string;
  is_manual: boolean;
  posted_at: string | null;
  created_at: string;
  latest_evaluation: ATSEvaluation | null;
  artifacts: TailoredArtifact[];
  application: ApplicationRecord | null;
  warm_contacts: NetworkContact[];
}

export interface ApplicationWithJob {
  application: ApplicationRecord;
  job_title: string;
  company: string;
  location: string | null;
  job_url: string;
  overall_score: number | null;
  recommendation: string | null;
  source: string;
  is_remote: boolean;
  is_manual: boolean;
  salary_text: string | null;
  pipeline_run_id: number | null;
  external_id: string | null;
  posted_at: string | null;
  job_created_at: string | null;
  latest_evaluation: ATSEvaluation | null;
  warm_contacts_count: number;
  artifacts_count: number;
  has_tailored_resume: boolean;
  has_cover_letter: boolean;
  match_score: number | null;
  match_status: string | null;
  matched_skills: string[];
  matched_role_terms: string[];
  meta: JobMetaSummary;
}

export interface NetworkMatchItem {
  job_id: number;
  job_title: string;
  company: string;
  job_url: string;
  overall_score: number | null;
  contacts: NetworkContact[];
}

export interface PortedSkillInfo {
  name: string;
  description: string;
  folder: string;
  skill_path: string;
  has_scripts: boolean;
  pipeline_integration: string;
}
