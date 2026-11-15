"""Unified T3Code-style ProviderManager managing local CLIs, Ollama, and Cloud APIs."""

from __future__ import annotations

import json
import re
from typing import Protocol

from app.config import get_settings
from app.schemas import (
    ATSEvaluationResult,
    CoverLetterResult,
    ParsedCV,
    ProviderInfo,
    ProviderModelOption,
    ProvidersOverview,
    TailoredResumeResult,
)
from app.services.providers.adapters import (
    AnthropicAPIAdapter,
    AntigravityCLIAdapter,
    BaseAdapter,
    ClaudeCLIAdapter,
    CodexCLIAdapter,
    GeminiAPIAdapter,
    GeminiCLIAdapter,
    OllamaAdapter,
    OpenAIAPIAdapter,
    ProviderConfigError,
    ProviderExecutionError,
)
from app.services.providers.catalog import (
    CURATED_CATALOGS,
    PROVIDER_DEFINITIONS,
    PROVIDER_ORDER,
    merge_model_lists,
)
from app.services.providers.detector import (
    LocalProbeResult,
    probe_antigravity_cli,
    probe_claude_cli,
    probe_codex_cli,
    probe_gemini_cli,
    probe_ollama,
)
from app.services.skill_loader import SkillLoader


class LLMProviderProtocol(Protocol):
    """Interface implemented by ProviderManager and test stubs."""

    @property
    def model(self) -> str: ...

    @property
    def active_provider_id(self) -> str: ...

    @property
    def active_provider_name(self) -> str: ...

    @property
    def is_configured(self) -> bool: ...

    def parse_cv(self, raw_cv_text: str) -> ParsedCV: ...

    def evaluate_cv_ats(
        self,
        *,
        raw_cv_text: str,
        parsed_cv: dict | None,
        deterministic_checks: dict,
        job_title: str,
        company: str,
        location: str | None,
        is_remote: bool,
        salary_text: str | None,
        description_text: str,
        search_preferences: dict,
    ) -> ATSEvaluationResult: ...

    def tailor_resume(
        self,
        *,
        raw_cv_text: str,
        work_history_notes: str | None,
        job_title: str,
        company: str,
        description_text: str,
        ats_evaluation: dict | None,
        output_format: str = "markdown",
        raw_cv_source: str | None = None,
    ) -> TailoredResumeResult: ...

    def generate_cover_letter(
        self,
        *,
        raw_cv_text: str,
        work_history_notes: str | None,
        tailored_resume_markdown: str | None,
        job_title: str,
        company: str,
        description_text: str,
        ats_evaluation: dict | None,
    ) -> CoverLetterResult: ...


_FENCE_RE = re.compile(r"^\s*```[a-zA-Z]*\s*\n(.*?)\n?```\s*$", re.DOTALL)


def _strip_code_fence(text: str) -> str:
    """Remove a single wrapping ```latex ... ``` fence that some models add."""
    match = _FENCE_RE.match(text or "")
    return match.group(1).strip() if match else (text or "").strip()


def _looks_like_latex_document(text: str) -> bool:
    return r"\documentclass" in text and r"\end{document}" in text


def _mask_key(key: str) -> str | None:
    clean = key.strip()
    if not clean:
        return None
    if len(clean) <= 8:
        return "*" * len(clean)
    return f"{clean[:4]}...{clean[-4:]}"


class ProviderManager:
    """Auto-discovers local providers & manages active model selection across all AI backends."""

    def __init__(self, skill_loader: SkillLoader | None = None, auto_detect: bool = True):
        settings = get_settings()
        self._skills = skill_loader or SkillLoader()

        self._api_keys: dict[str, str] = {
            "gemini_api": settings.effective_gemini_key,
            "anthropic_api": settings.anthropic_api_key.strip(),
            "openai_api": settings.openai_api_key.strip(),
        }
        self._base_urls: dict[str, str] = {
            "openai_api": settings.openai_base_url.strip() or "https://api.openai.com/v1",
            "ollama": settings.ollama_base_url.strip() or "http://localhost:11434",
        }
        self._cli_paths: dict[str, str] = {
            "antigravity_cli": settings.agy_cli_path.strip(),
            "claude_cli": settings.claude_cli_path.strip(),
            "codex_cli": settings.codex_cli_path.strip(),
            "gemini_cli": settings.gemini_cli_path.strip(),
        }

        self._probes: dict[str, LocalProbeResult] = {}
        self._live_models: dict[str, list[ProviderModelOption]] = {}

        if auto_detect:
            self.detect_local_providers(fetch_cloud_models=False)

        self._active_provider_id = self._pick_initial_provider(settings.llm_provider.strip())
        self._active_model = self._pick_initial_model(settings.llm_model.strip(), settings.gemini_model.strip())

    def _pick_initial_provider(self, explicit_provider: str) -> str:
        if explicit_provider and explicit_provider in PROVIDER_DEFINITIONS:
            return explicit_provider
        for pid in PROVIDER_ORDER:
            if pid in self._probes and self._probes[pid].ready:
                return pid
            if pid in self._api_keys and self._api_keys[pid]:
                return pid
        for pid in ("antigravity_cli", "claude_cli", "codex_cli", "gemini_cli"):
            if pid in self._probes and self._probes[pid].detected:
                return pid
        return "gemini_api"

    def _pick_initial_model(self, explicit_model: str, legacy_gemini_model: str) -> str:
        if explicit_model:
            return explicit_model
        if self._active_provider_id in ("gemini_api", "gemini_cli") and legacy_gemini_model:
            return legacy_gemini_model
        probe = self._probes.get(self._active_provider_id)
        if probe and probe.live_models:
            return probe.live_models[0].id
        return PROVIDER_DEFINITIONS[self._active_provider_id].default_model

    def detect_local_providers(self, *, fetch_cloud_models: bool = False) -> None:
        """Scan the local machine for Antigravity, Claude, Codex, Gemini CLIs, and Ollama."""
        self._probes = {
            "antigravity_cli": probe_antigravity_cli(self._cli_paths.get("antigravity_cli")),
            "claude_cli": probe_claude_cli(self._cli_paths.get("claude_cli")),
            "codex_cli": probe_codex_cli(self._cli_paths.get("codex_cli")),
            "gemini_cli": probe_gemini_cli(self._cli_paths.get("gemini_cli")),
            "ollama": probe_ollama(self._base_urls.get("ollama", "http://localhost:11434")),
        }
        for pid, probe in self._probes.items():
            if probe.live_models:
                self._live_models[pid] = probe.live_models

        if fetch_cloud_models:
            for pid in ("gemini_api", "anthropic_api", "openai_api"):
                if self._api_keys.get(pid):
                    self.refresh_models(pid)

    def _build_adapter(self, provider_id: str) -> BaseAdapter:
        if provider_id == "antigravity_cli":
            exe = (self._probes.get("antigravity_cli") or LocalProbeResult(provider_id, False, False)).executable_path
            return AntigravityCLIAdapter(executable_path=exe)
        if provider_id == "claude_cli":
            exe = (self._probes.get("claude_cli") or LocalProbeResult(provider_id, False, False)).executable_path
            return ClaudeCLIAdapter(executable_path=exe)
        if provider_id == "codex_cli":
            exe = (self._probes.get("codex_cli") or LocalProbeResult(provider_id, False, False)).executable_path
            return CodexCLIAdapter(executable_path=exe)
        if provider_id == "gemini_cli":
            exe = (self._probes.get("gemini_cli") or LocalProbeResult(provider_id, False, False)).executable_path
            return GeminiCLIAdapter(executable_path=exe)
        if provider_id == "ollama":
            return OllamaAdapter(base_url=self._base_urls.get("ollama", "http://localhost:11434"))
        if provider_id == "gemini_api":
            return GeminiAPIAdapter(api_key=self._api_keys.get("gemini_api", ""))
        if provider_id == "anthropic_api":
            return AnthropicAPIAdapter(api_key=self._api_keys.get("anthropic_api", ""))
        if provider_id == "openai_api":
            return OpenAIAPIAdapter(
                api_key=self._api_keys.get("openai_api", ""),
                base_url=self._base_urls.get("openai_api", "https://api.openai.com/v1"),
            )
        raise ProviderConfigError(f"Unknown provider: {provider_id}")

    def _is_provider_ready(self, provider_id: str) -> bool:
        if provider_id in self._probes:
            return self._probes[provider_id].ready
        return bool(self._api_keys.get(provider_id))

    @property
    def active_provider_id(self) -> str:
        return self._active_provider_id

    @property
    def active_provider_name(self) -> str:
        return PROVIDER_DEFINITIONS[self._active_provider_id].name

    @property
    def model(self) -> str:
        return self._active_model

    @property
    def is_configured(self) -> bool:
        return self._is_provider_ready(self._active_provider_id)

    @property
    def key_source(self) -> str:
        if self._active_provider_id in self._probes:
            return "local"
        return "configured" if self._api_keys.get(self._active_provider_id) else "unconfigured"

    def masked_key(self, provider_id: str | None = None) -> str | None:
        pid = provider_id or "gemini_api"
        return _mask_key(self._api_keys.get(pid, ""))

    def configure(self, api_key: str | None, model: str | None = None) -> None:
        """Legacy helper preserving `/api/settings/gemini` compatibility."""
        if api_key is not None and api_key.strip():
            self._api_keys["gemini_api"] = api_key.strip()
            self._active_provider_id = "gemini_api"
            self.refresh_models("gemini_api")
        if model is not None and model.strip():
            self._active_model = model.strip()

    def select_provider(
        self,
        *,
        provider_id: str,
        model: str,
        api_key: str | None = None,
        base_url: str | None = None,
        cli_path: str | None = None,
    ) -> ProvidersOverview:
        """Select active provider & model and apply optional runtime credentials or CLI path."""
        if provider_id not in PROVIDER_DEFINITIONS:
            raise ProviderConfigError(f"Unsupported provider '{provider_id}'.")

        if api_key is not None and api_key.strip() and provider_id in self._api_keys:
            self._api_keys[provider_id] = api_key.strip()
        if base_url is not None and base_url.strip() and provider_id in self._base_urls:
            self._base_urls[provider_id] = base_url.strip().rstrip("/")
        if cli_path is not None and provider_id in self._cli_paths:
            self._cli_paths[provider_id] = cli_path.strip()

        if provider_id in ("antigravity_cli", "claude_cli", "codex_cli", "gemini_cli", "ollama"):
            self.detect_local_providers(fetch_cloud_models=False)
        elif api_key and api_key.strip():
            self.refresh_models(provider_id)

        self._active_provider_id = provider_id
        self._active_model = model.strip() or PROVIDER_DEFINITIONS[provider_id].default_model
        return self.get_overview()

    def refresh_models(self, provider_id: str) -> ProviderInfo:
        """Query the provider for live available models and merge with its full catalog."""
        if provider_id not in PROVIDER_DEFINITIONS:
            raise ProviderConfigError(f"Unsupported provider '{provider_id}'.")
        if provider_id in ("antigravity_cli", "claude_cli", "codex_cli", "gemini_cli", "ollama"):
            self.detect_local_providers(fetch_cloud_models=False)
        live = self._build_adapter(provider_id).fetch_live_models()
        if live:
            self._live_models[provider_id] = live
        return self.get_provider_info(provider_id)

    def get_provider_info(self, provider_id: str) -> ProviderInfo:
        meta = PROVIDER_DEFINITIONS[provider_id]
        probe = self._probes.get(provider_id)
        live = self._live_models.get(provider_id)
        models = merge_model_lists(live, CURATED_CATALOGS.get(provider_id, []))
        default_model = models[0].id if (probe and probe.live_models and models) else meta.default_model

        if probe is not None:
            return ProviderInfo(
                id=meta.id,
                name=meta.name,
                kind=meta.kind,  # type: ignore[arg-type]
                detected=probe.detected,
                ready=probe.ready,
                status_text=probe.status_text,
                auth_detail=probe.auth_detail,
                executable_path=probe.executable_path,
                base_url=probe.base_url or self._base_urls.get(provider_id),
                masked_key=None,
                install_hint=meta.install_hint,
                default_model=default_model,
                models=models,
            )

        key = self._api_keys.get(provider_id, "")
        ready = bool(key)
        return ProviderInfo(
            id=meta.id,
            name=meta.name,
            kind=meta.kind,  # type: ignore[arg-type]
            detected=ready,
            ready=ready,
            status_text="Key configured" if ready else "API key required",
            auth_detail=f"Key: {_mask_key(key)}" if ready else "No API key set yet",
            executable_path=None,
            base_url=self._base_urls.get(provider_id),
            masked_key=_mask_key(key),
            install_hint=meta.install_hint,
            default_model=default_model,
            models=models,
        )

    def get_overview(self) -> ProvidersOverview:
        providers = [self.get_provider_info(pid) for pid in PROVIDER_ORDER]
        detected_count = sum(1 for p in providers if p.detected)
        return ProvidersOverview(
            active_provider_id=self._active_provider_id,
            active_provider_name=self.active_provider_name,
            active_model=self._active_model,
            active_ready=self.is_configured,
            detected_count=detected_count,
            providers=providers,
        )

    def test_connection(
        self,
        provider_id: str | None = None,
        model: str | None = None,
    ) -> tuple[bool, float, str]:
        pid = provider_id or self._active_provider_id
        mdl = (model or "").strip() or (
            self._active_model if pid == self._active_provider_id else PROVIDER_DEFINITIONS[pid].default_model
        )
        return self._build_adapter(pid).test_connection(mdl)

    # ------------------------------------------------------------------
    # LLMProviderProtocol Methods (shared across all 8 backends)
    # ------------------------------------------------------------------

    def _generate_active(
        self,
        *,
        system_instruction: str,
        prompt: str,
        schema: type[ParsedCV] | type[ATSEvaluationResult] | type[TailoredResumeResult] | type[CoverLetterResult],
        temperature: float,
    ):
        adapter = self._build_adapter(self._active_provider_id)
        return adapter.generate_structured(
            system_instruction=system_instruction,
            prompt=prompt,
            schema=schema,
            model=self._active_model,
            temperature=temperature,
        )

    def parse_cv(self, raw_cv_text: str) -> ParsedCV:
        system = (
            "You are a precise CV parser. Extract only facts explicitly stated in the resume text. "
            "Never invent skills, dates, titles, or contact details."
        )
        prompt = f"Parse the following candidate CV into the target JSON schema:\n\n{raw_cv_text}"
        return self._generate_active(
            system_instruction=system,
            prompt=prompt,
            schema=ParsedCV,
            temperature=0.0,
        )

    def evaluate_cv_ats(
        self,
        *,
        raw_cv_text: str,
        parsed_cv: dict | None,
        deterministic_checks: dict,
        job_title: str,
        company: str,
        location: str | None,
        is_remote: bool,
        salary_text: str | None,
        description_text: str,
        search_preferences: dict,
    ) -> ATSEvaluationResult:
        fit_guide = self._skills.get_fit_scoring_guide()
        eval_guide = self._skills.get_job_evaluation_guide()
        priority = self._skills.get_priority_hierarchy()

        system = (
            "You are an Applicant Tracking System (ATS) analyzer and technical career evaluator.\n"
            "Follow these workspace skill guidelines strictly:\n\n"
            f"{priority}\n\n{fit_guide}\n\n{eval_guide}\n\n"
            "Strict grounding rules:\n"
            "- Only list keywords in matched_keywords if genuinely present in the candidate CV.\n"
            "- Only list keywords in missing_keywords if present in the job description and absent from CV.\n"
            "- Calibrate overall_score as a realistic ATS + fit rating (0-100): "
            "80-100 strong_apply, 65-79 apply, 45-64 stretch, 0-44 skip.\n"
            "- If excluded keywords or hard location/remote dealbreakers trigger, recommend 'skip' with overall_score <= 35."
        )
        prompt = (
            "Evaluate the candidate's CV against this target job posting.\n\n"
            f"### Target Job\n"
            f"- Title: {job_title}\n"
            f"- Company: {company}\n"
            f"- Location: {location or 'Unspecified'} (Remote: {is_remote})\n"
            f"- Salary: {salary_text or 'Unspecified'}\n"
            f"- Description:\n{description_text[:12000]}\n\n"
            f"### Candidate Search Preferences\n{json.dumps(search_preferences, indent=2)}\n\n"
            f"### Deterministic ATS Pre-check Findings\n{json.dumps(deterministic_checks, indent=2)}\n\n"
            f"### Parsed CV Summary\n{json.dumps(parsed_cv or {}, indent=2)}\n\n"
            f"### Raw Candidate CV\n{raw_cv_text[:14000]}"
        )
        return self._generate_active(
            system_instruction=system,
            prompt=prompt,
            schema=ATSEvaluationResult,
            temperature=0.1,
        )

    def tailor_resume(
        self,
        *,
        raw_cv_text: str,
        work_history_notes: str | None,
        job_title: str,
        company: str,
        description_text: str,
        ats_evaluation: dict | None,
        output_format: str = "markdown",
        raw_cv_source: str | None = None,
    ) -> TailoredResumeResult:
        tailor_guide = self._skills.get_tailor_resume_guide()
        priority = self._skills.get_priority_hierarchy()

        if output_format == "latex":
            format_instruction = (
                "OUTPUT FORMAT = COMPILABLE LATEX (.tex):\n"
                "- Return a complete, valid, compilable LaTeX document inside `tailored_resume_markdown`.\n"
                "- If Original LaTeX Source is provided below, preserve its exact \\documentclass, packages, "
                "custom macros, and layout structure while reordering/rewriting only the summary, bullets, and skills.\n"
                "- If no LaTeX source was provided, emit a clean, single-column, ATS-friendly LaTeX article resume.\n"
                "- Escape special characters properly (\\%, \\&, \\$, \\_, \\#) and NEVER use em dashes."
            )
            source_section = (
                f"\n\n### Original LaTeX Source (.tex)\n{raw_cv_source[:14000]}"
                if raw_cv_source
                else ""
            )
        else:
            format_instruction = (
                "OUTPUT FORMAT = CLEAN MARKDOWN (.md):\n"
                "- Return clean Markdown inside `tailored_resume_markdown`."
            )
            source_section = ""

        system = (
            f"{priority}\n\n{tailor_guide}\n\n{format_instruction}\n\n"
            "CRITICAL REMINDER: Never fabricate skills, metrics, employers, dates, or job titles. "
            "Never use em dashes; use hyphens or commas."
        )
        prompt = (
            f"Create an ATS-optimized tailored resume for **{job_title}** at **{company}**.\n\n"
            f"### Job Posting\n{description_text[:12000]}\n\n"
            f"### Prior ATS Evaluation\n{json.dumps(ats_evaluation or {}, indent=2)}\n\n"
            f"### Work History Notes (Verified Extra Context)\n{work_history_notes or 'None provided.'}\n\n"
            f"### Original Candidate CV (Plain Text)\n{raw_cv_text[:14000]}"
            f"{source_section}"
        )
        if output_format == "latex":
            # Restate at the end: the tailoring skill and field name otherwise bias models toward Markdown.
            prompt += (
                "\n\n### REQUIRED OUTPUT FORMAT\n"
                "`tailored_resume_markdown` MUST contain a complete LaTeX document that starts with "
                "\\documentclass and ends with \\end{document}. Do NOT return Markdown "
                "(no '#' headings, no '**bold**', no '- ' bullet lists outside LaTeX environments)."
            )

        result = self._generate_active(
            system_instruction=system,
            prompt=prompt,
            schema=TailoredResumeResult,
            temperature=0.25,
        )
        if output_format != "latex":
            return result

        result.tailored_resume_markdown = _strip_code_fence(result.tailored_resume_markdown)
        if _looks_like_latex_document(result.tailored_resume_markdown):
            return result

        # One corrective retry before giving up, so Markdown is never saved as a .tex artifact.
        retry = self._generate_active(
            system_instruction=system,
            prompt=(
                prompt
                + "\n\nYour previous answer was Markdown, which is invalid here. Return the same "
                "tailored content as a full compilable LaTeX document (\\documentclass ... "
                "\\end{document})."
            ),
            schema=TailoredResumeResult,
            temperature=0.1,
        )
        retry.tailored_resume_markdown = _strip_code_fence(retry.tailored_resume_markdown)
        if _looks_like_latex_document(retry.tailored_resume_markdown):
            return retry
        raise ProviderExecutionError(
            "The AI model returned Markdown instead of LaTeX twice. Try again, or pick a "
            "stronger model in AI provider settings."
        )

    def generate_cover_letter(
        self,
        *,
        raw_cv_text: str,
        work_history_notes: str | None,
        tailored_resume_markdown: str | None,
        job_title: str,
        company: str,
        description_text: str,
        ats_evaluation: dict | None,
    ) -> CoverLetterResult:
        cover_guide = self._skills.get_cover_letter_guide()
        priority = self._skills.get_priority_hierarchy()
        system = (
            f"{priority}\n\n{cover_guide}\n\n"
            "CRITICAL REMINDER: 250-350 words, start with 'Dear Hiring Manager,', end with 'Regards, [Name]', "
            "hyphens only (zero em dashes), strict company-attribution & tense lock."
        )
        prompt = (
            f"Write a tailored cover letter for **{job_title}** at **{company}**.\n\n"
            f"### Job Posting\n{description_text[:10000]}\n\n"
            f"### ATS Match Context\n{json.dumps(ats_evaluation or {}, indent=2)}\n\n"
            f"### Tailored Resume (if available)\n{tailored_resume_markdown or 'Not yet generated.'}\n\n"
            f"### Work History Notes\n{work_history_notes or 'None provided.'}\n\n"
            f"### Original Candidate CV\n{raw_cv_text[:12000]}"
        )
        return self._generate_active(
            system_instruction=system,
            prompt=prompt,
            schema=CoverLetterResult,
            temperature=0.35,
        )


_manager_singleton: ProviderManager | None = None


def get_llm_provider() -> ProviderManager:
    """FastAPI singleton accessor for the active T3Code-style ProviderManager."""
    global _manager_singleton
    if _manager_singleton is None:
        _manager_singleton = ProviderManager()
    return _manager_singleton
