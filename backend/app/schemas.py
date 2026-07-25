"""Pydantic v2 schemas for API requests/responses and Gemini structured outputs."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


# ---------------------------------------------------------------------------
# Gemini Structured Output Schemas (passed as response_schema to google-genai)
# ---------------------------------------------------------------------------


class ParsedCVRole(BaseModel):
    title: str = Field(description="Job title")
    company: str = Field(description="Employer name")
    dates: str = Field(default="", description="Employment date range")
    highlights: list[str] = Field(default_factory=list, description="Key accomplishments")


class ParsedCV(BaseModel):
    full_name: str = Field(default="", description="Candidate full name")
    email: str = Field(default="", description="Email address if stated")
    phone: str = Field(default="", description="Phone number if stated")
    location: str = Field(default="", description="City/Country if stated")
    headline: str = Field(default="", description="Professional summary or current role")
    years_of_experience_estimate: float = Field(
        default=0.0, ge=0.0, le=60.0, description="Estimated total years of relevant experience"
    )
    skills: list[str] = Field(default_factory=list, description="Technical and domain skills explicitly in CV")
    roles: list[ParsedCVRole] = Field(default_factory=list, description="Work experience entries")
    education: list[str] = Field(default_factory=list, description="Education degrees or certifications")


class ATSEvaluationResult(BaseModel):
    overall_score: float = Field(ge=0.0, le=100.0, description="Weighted overall ATS and job fit score 0-100")
    ats_keyword_score: float = Field(ge=0.0, le=100.0, description="Keyword & terminology alignment score 0-100")
    skills_match_score: float = Field(ge=0.0, le=100.0, description="Must-have and preferred skills coverage 0-100")
    experience_match_score: float = Field(
        ge=0.0, le=100.0, description="Seniority, years, and domain relevance 0-100"
    )
    ats_readability_score: float = Field(
        ge=0.0, le=100.0, description="ATS parseability, structure, and bullet impact quality 0-100"
    )
    recommendation: Literal["strong_apply", "apply", "stretch", "skip"] = Field(
        description="Final fit recommendation tier"
    )
    matched_keywords: list[str] = Field(default_factory=list, description="JD keywords clearly evidenced in CV")
    missing_keywords: list[str] = Field(default_factory=list, description="JD keywords missing from CV")
    strengths: list[str] = Field(default_factory=list, description="Concrete reasons candidate fits this job")
    gaps: list[str] = Field(default_factory=list, description="Concrete experience or skill gaps")
    formatting_issues: list[str] = Field(
        default_factory=list, description="ATS formatting or structure risks detected"
    )
    suggestions: list[str] = Field(
        default_factory=list, description="Specific, honest improvements to raise CV ATS score"
    )
    rationale: str = Field(description="Concise 2-4 sentence explanation of the rating")


class TailoredResumeResult(BaseModel):
    tailored_resume_markdown: str = Field(
        description=(
            "Complete tailored resume in the requested output format (Markdown, or a full "
            "compilable LaTeX document when LaTeX is requested), following strict factual accuracy"
        )
    )
    change_summary: str = Field(
        description="Concise summary of bullets reordered, reframed, and highlighted"
    )
    unverified_or_missing_keywords: list[str] = Field(
        default_factory=list,
        description="Keywords from the JD intentionally left out because they are not evidenced in the CV",
    )


class CoverLetterResult(BaseModel):
    cover_letter_markdown: str = Field(
        description="250-350 word human-sounding cover letter starting with Dear Hiring Manager,"
    )
    highlighted_achievements: list[str] = Field(
        default_factory=list, description="Verified achievements connected to the employer's needs"
    )


# ---------------------------------------------------------------------------
# API Request & Response Schemas
# ---------------------------------------------------------------------------


class HealthResponse(BaseModel):
    status: str
    database: str
    database_error: str | None = None
    gemini_configured: bool
    gemini_model: str
    active_provider: str = "gemini_api"
    active_provider_name: str = "Google Gemini API"
    active_model: str = "gemini-3.8-flash"
    provider_ready: bool = False
    detected_providers_count: int = 0
    skills_count: int


class ProviderModelOption(BaseModel):
    id: str
    label: str
    family: str = ""
    tier: str = ""
    live_discovered: bool = False


class ProviderInfo(BaseModel):
    id: str
    name: str
    kind: Literal["local_cli", "local_service", "cloud_api"]
    detected: bool
    ready: bool
    status_text: str
    auth_detail: str | None = None
    executable_path: str | None = None
    base_url: str | None = None
    masked_key: str | None = None
    install_hint: str
    default_model: str
    models: list[ProviderModelOption] = Field(default_factory=list)


class ProvidersOverview(BaseModel):
    active_provider_id: str
    active_provider_name: str
    active_model: str
    active_ready: bool
    detected_count: int
    providers: list[ProviderInfo]


class ProviderSelectRequest(BaseModel):
    provider_id: str
    model: str = Field(min_length=1, max_length=160)
    api_key: str | None = None
    base_url: str | None = None
    cli_path: str | None = None


class ProviderTestRequest(BaseModel):
    provider_id: str | None = None
    model: str | None = None


class ProviderTestResponse(BaseModel):
    ok: bool
    provider_id: str
    model: str
    latency_ms: float | None = None
    message: str


class GeminiSettingsRead(BaseModel):
    configured: bool
    masked_key: str | None = None
    model: str
    source: str


class GeminiSettingsUpdate(BaseModel):
    api_key: str | None = None
    model: str = Field(min_length=2, max_length=120)


class GeminiTestResponse(BaseModel):
    ok: bool
    model: str
    latency_ms: float | None = None
    message: str


class CandidateProfileUpsert(BaseModel):
    full_name: str | None = None
    email: str | None = None
    phone: str | None = None
    location: str | None = None
    raw_cv_text: str = Field(min_length=10)
    cv_format: str | None = None
    raw_cv_source: str | None = None
    source_filename: str | None = None
    work_history_notes: str | None = None


class CandidateProfileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str | None
    email: str | None
    phone: str | None
    location: str | None
    raw_cv_text: str
    cv_format: str = "text"
    raw_cv_source: str | None = None
    source_filename: str | None
    parsed_cv_json: dict | None
    work_history_notes: str | None
    created_at: datetime
    updated_at: datetime


class TailorResumeRequest(BaseModel):
    output_format: Literal["auto", "markdown", "latex"] = "auto"


class SourcesConfig(BaseModel):
    # Major platforms via JobSpy
    linkedin: bool = True
    indeed: bool = True
    glassdoor: bool = False
    zip_recruiter: bool = False
    google_jobs: bool = False
    bayt: bool = False
    country_indeed: str = "USA"
    hours_old: int = Field(default=168, ge=1, le=720)

    # Direct public APIs & RSS feeds
    remotive: bool = True
    arbeitnow: bool = True
    remoteok: bool = True
    himalayas: bool = True
    jobicy: bool = True
    weworkremotely: bool = True
    themuse: bool = False

    # Company ATS boards
    greenhouse_boards: list[str] = Field(default_factory=list)
    lever_companies: list[str] = Field(default_factory=list)
    ashby_boards: list[str] = Field(default_factory=list)
    smartrecruiters_companies: list[str] = Field(default_factory=list)

    # Matching & concurrency behavior
    match_strictness: Literal["strict", "balanced"] = "strict"
    include_cached_db_jobs: bool = True
    concurrency: int = Field(default=3, ge=1, le=8)


class SearchProfileUpsert(BaseModel):
    candidate_profile_id: int | None = None
    name: str = "Default Job Search"
    target_roles: list[str] = Field(default_factory=list)
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    locations: list[str] = Field(default_factory=list)
    remote_preference: Literal["any", "remote", "hybrid", "onsite"] = "any"
    excluded_keywords: list[str] = Field(default_factory=list)
    min_salary: int | None = None
    max_jobs_to_evaluate: int = Field(default=10, ge=1, le=30)
    sources_config: SourcesConfig = Field(default_factory=SourcesConfig)


class SearchProfileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    candidate_profile_id: int
    name: str
    target_roles: list[str]
    required_skills: list[str]
    preferred_skills: list[str]
    locations: list[str]
    remote_preference: str
    excluded_keywords: list[str]
    min_salary: int | None
    max_jobs_to_evaluate: int
    sources_config: dict
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ManualJobPasteInput(BaseModel):
    title: str = Field(min_length=2, max_length=300)
    company: str = Field(min_length=1, max_length=255)
    location: str | None = None
    is_remote: bool = False
    salary_text: str | None = None
    url: str | None = None
    description_text: str = Field(min_length=20)


class ManualJobRequest(BaseModel):
    url: str | None = None
    paste: ManualJobPasteInput | None = None
    evaluate_immediately: bool = False
    candidate_profile_id: int | None = None
    search_profile_id: int | None = None


class PipelineRunRequest(BaseModel):
    candidate_profile_id: int | None = None
    search_profile_id: int | None = None
    manual_urls: list[str] = Field(default_factory=list)
    manual_jobs: list[ManualJobPasteInput] = Field(default_factory=list)
    extra_keywords: list[str] = Field(default_factory=list)
    max_jobs_to_evaluate: int | None = Field(default=None, ge=1, le=30)
    concurrency: int | None = Field(default=None, ge=1, le=8)
    include_cached_db_jobs: bool | None = None


class PipelineRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    candidate_profile_id: int
    search_profile_id: int
    trigger_type: str
    status: str
    current_stage: str | None
    stage_logs: list[dict]
    stats: dict
    error_message: str | None
    started_at: datetime
    finished_at: datetime | None


class ATSEvaluationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    pipeline_run_id: int | None
    candidate_profile_id: int
    job_id: int
    overall_score: float
    ats_keyword_score: float
    skills_match_score: float
    experience_match_score: float
    ats_readability_score: float
    recommendation: str
    matched_keywords: list[str]
    missing_keywords: list[str]
    strengths: list[str]
    gaps: list[str]
    formatting_issues: list[str]
    suggestions: list[str]
    deterministic_checks: dict
    rationale: str
    warm_contacts_count: int
    model_used: str
    created_at: datetime


class TailoredArtifactRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    candidate_profile_id: int
    job_id: int
    ats_evaluation_id: int | None
    artifact_type: str
    content_markdown: str
    change_summary: str | None
    metadata_json: dict | None
    model_used: str
    created_at: datetime


class ApplicationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    candidate_profile_id: int
    job_id: int
    status: str
    notes: str | None
    applied_at: datetime | None
    follow_up_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ApplicationUpdate(BaseModel):
    status: Literal[
        "discovered", "shortlisted", "tailored", "applied", "interviewing", "offer", "rejected"
    ]
    notes: str | None = None
    follow_up_at: datetime | None = None


class NetworkContactRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    candidate_profile_id: int
    first_name: str
    last_name: str
    company: str
    company_normalized: str
    position: str | None
    email: str | None
    profile_url: str | None
    connected_on: str | None
    created_at: datetime


class JobMetaSummary(BaseModel):
    job_type: str | None = None
    job_level: str | None = None
    department: str | None = None
    tags: list[str] = Field(default_factory=list)
    company_industry: str | None = None
    description_word_count: int = 0
    salary_estimate_annual: float | None = None


class JobListItem(BaseModel):
    id: int
    source: str
    url: str
    title: str
    company: str
    location: str | None
    is_remote: bool
    salary_text: str | None
    is_manual: bool
    posted_at: datetime | None
    created_at: datetime
    latest_evaluation: ATSEvaluationRead | None = None
    application_status: str | None = None
    warm_contacts_count: int = 0
    artifacts_count: int = 0
    match_score: float | None = None
    match_status: str | None = None
    matched_skills: list[str] = Field(default_factory=list)
    pipeline_run_id: int | None = None
    external_id: str | None = None
    application_notes: str | None = None
    applied_at: datetime | None = None
    follow_up_at: datetime | None = None
    application_updated_at: datetime | None = None
    has_tailored_resume: bool = False
    has_cover_letter: bool = False
    matched_role_terms: list[str] = Field(default_factory=list)
    meta: JobMetaSummary = Field(default_factory=JobMetaSummary)


class JobsCountsResponse(BaseModel):
    matched_count: int
    evaluated_count: int
    archived_total: int


class JobDetailResponse(BaseModel):
    id: int
    pipeline_run_id: int | None
    source: str
    external_id: str | None
    url: str
    canonical_url: str
    title: str
    company: str
    location: str | None
    is_remote: bool
    salary_text: str | None
    description_text: str
    is_manual: bool
    posted_at: datetime | None
    created_at: datetime
    latest_evaluation: ATSEvaluationRead | None = None
    artifacts: list[TailoredArtifactRead] = Field(default_factory=list)
    application: ApplicationRead | None = None
    warm_contacts: list[NetworkContactRead] = Field(default_factory=list)


class ApplicationWithJob(BaseModel):
    application: ApplicationRead
    job_title: str
    company: str
    location: str | None
    job_url: str
    overall_score: float | None = None
    recommendation: str | None = None
    source: str = ""
    is_remote: bool = False
    is_manual: bool = False
    salary_text: str | None = None
    pipeline_run_id: int | None = None
    external_id: str | None = None
    posted_at: datetime | None = None
    job_created_at: datetime | None = None
    latest_evaluation: ATSEvaluationRead | None = None
    warm_contacts_count: int = 0
    artifacts_count: int = 0
    has_tailored_resume: bool = False
    has_cover_letter: bool = False
    match_score: float | None = None
    match_status: str | None = None
    matched_skills: list[str] = Field(default_factory=list)
    matched_role_terms: list[str] = Field(default_factory=list)
    meta: JobMetaSummary = Field(default_factory=JobMetaSummary)


class NetworkMatchItem(BaseModel):
    job_id: int
    job_title: str
    company: str
    job_url: str
    overall_score: float | None = None
    contacts: list[NetworkContactRead]


class PortedSkillInfo(BaseModel):
    name: str
    description: str
    folder: str
    skill_path: str
    has_scripts: bool
    pipeline_integration: str
