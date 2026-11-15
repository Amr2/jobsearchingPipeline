"""Tests for T3Code-style local/cloud provider detection, model catalogs, and adapters."""

import json

import httpx
import respx

from app.schemas import ParsedCV
from app.services.providers.adapters import (
    AnthropicAPIAdapter,
    AntigravityCLIAdapter,
    ClaudeCLIAdapter,
    CodexCLIAdapter,
    OllamaAdapter,
    OpenAIAPIAdapter,
)
from app.services.providers.catalog import CURATED_CATALOGS, PROVIDER_ORDER
from app.services.providers.detector import LocalProbeResult, parse_agy_models_output
from app.services.providers.manager import ProviderManager


def test_parse_agy_models_output_extracts_live_slugs():
    raw = """
    gemini-4-carbon\tGemini 4 Carbon\tUltra
    gemini-4-neon\tGemini 4 Neon\tPro
    claude-opus-5-5\tClaude Opus 5.5\tPro
    """
    models = parse_agy_models_output(raw)
    ids = [m.id for m in models]
    assert ids == ["gemini-4-carbon", "gemini-4-neon", "claude-opus-5-5"]
    assert all(m.live_discovered for m in models)


def test_curated_catalogs_cover_all_providers_with_full_model_lists():
    for pid in PROVIDER_ORDER:
        models = CURATED_CATALOGS[pid]
        assert len(models) >= 4, f"Expected full model catalog for {pid}"


def test_cli_adapters_parse_structured_outputs(monkeypatch):
    def fake_agy_run(cmd, *, stdin_text=None, timeout=120.0):
        payload = {
            "status": "SUCCESS",
            "structured_output": {
                "full_name": "Alex Taylor",
                "email": "alex@example.com",
                "skills": ["Python", "PostgreSQL"],
            },
        }
        return 0, json.dumps(payload), ""

    monkeypatch.setattr("app.services.providers.adapters._run_cli", fake_agy_run)
    agy = AntigravityCLIAdapter(executable_path="agy.exe")
    parsed = agy.generate_structured(
        system_instruction="sys",
        prompt="cv",
        schema=ParsedCV,
        model="gemini-4-neon",
    )
    assert parsed.full_name == "Alex Taylor"
    assert "Python" in parsed.skills

    def fake_claude_run(cmd, *, stdin_text=None, timeout=120.0):
        return 0, json.dumps({"is_error": False, "structured_output": {"full_name": "Claude User"}}), ""

    monkeypatch.setattr("app.services.providers.adapters._run_cli", fake_claude_run)
    claude = ClaudeCLIAdapter(executable_path="claude.exe")
    assert claude.generate_structured(
        system_instruction="sys",
        prompt="cv",
        schema=ParsedCV,
        model="claude-opus-5-5",
    ).full_name == "Claude User"

    def fake_codex_run(cmd, *, stdin_text=None, timeout=120.0):
        # Output written to --output-last-message path or stdout fallback
        return 0, json.dumps({"full_name": "Codex User", "skills": ["Go"]}), ""

    monkeypatch.setattr("app.services.providers.adapters._run_cli", fake_codex_run)
    codex = CodexCLIAdapter(executable_path="codex.exe")
    res = codex.generate_structured(
        system_instruction="sys",
        prompt="cv",
        schema=ParsedCV,
        model="gpt-6.2-sol",
    )
    assert res.full_name == "Codex User"


@respx.mock
def test_cloud_and_ollama_adapters_fetch_live_models_and_generate():
    # Anthropic /v1/models & /v1/messages
    respx.get("https://api.anthropic.com/v1/models").mock(
        return_value=httpx.Response(
            200,
            json={"data": [{"id": "claude-opus-5-5", "display_name": "Claude Opus 5.5"}]},
        )
    )
    respx.post("https://api.anthropic.com/v1/messages").mock(
        return_value=httpx.Response(
            200,
            json={
                "content": [
                    {
                        "type": "tool_use",
                        "name": "emit_structured_result",
                        "input": {"full_name": "Anthropic Candidate", "skills": ["Rust"]},
                    }
                ]
            },
        )
    )
    ant = AnthropicAPIAdapter(api_key="sk-ant-test")
    assert [m.id for m in ant.fetch_live_models()] == ["claude-opus-5-5"]
    assert ant.generate_structured(
        system_instruction="sys",
        prompt="cv",
        schema=ParsedCV,
        model="claude-opus-5-5",
    ).full_name == "Anthropic Candidate"

    # OpenAI /v1/models & /v1/chat/completions
    respx.get("https://api.openai.com/v1/models").mock(
        return_value=httpx.Response(200, json={"data": [{"id": "gpt-6.2-astra"}]})
    )
    respx.post("https://api.openai.com/v1/chat/completions").mock(
        return_value=httpx.Response(
            200,
            json={
                "choices": [
                    {"message": {"content": json.dumps({"full_name": "OpenAI Candidate"})}}
                ]
            },
        )
    )
    oai = OpenAIAPIAdapter(api_key="sk-test")
    assert [m.id for m in oai.fetch_live_models()] == ["gpt-6.2-astra"]
    assert oai.generate_structured(
        system_instruction="sys",
        prompt="cv",
        schema=ParsedCV,
        model="gpt-6.2-astra",
    ).full_name == "OpenAI Candidate"

    # Ollama /api/tags & /api/chat
    respx.get("http://localhost:11434/api/tags").mock(
        return_value=httpx.Response(200, json={"models": [{"name": "qwen2.5:14b"}]})
    )
    respx.post("http://localhost:11434/api/chat").mock(
        return_value=httpx.Response(
            200,
            json={"message": {"content": json.dumps({"full_name": "Ollama Candidate"})}},
        )
    )
    oll = OllamaAdapter()
    assert [m.id for m in oll.fetch_live_models()] == ["qwen2.5:14b"]
    assert oll.generate_structured(
        system_instruction="sys",
        prompt="cv",
        schema=ParsedCV,
        model="qwen2.5:14b",
    ).full_name == "Ollama Candidate"


def test_provider_manager_auto_selects_detected_antigravity_and_switches(monkeypatch):
    monkeypatch.setattr(
        "app.services.providers.manager.probe_antigravity_cli",
        lambda *_a, **_kw: LocalProbeResult(
            provider_id="antigravity_cli",
            detected=True,
            ready=True,
            executable_path="agy.exe",
            status_text="Connected",
            live_models=parse_agy_models_output("gemini-4-neon\tGemini 4 Neon"),
        ),
    )
    monkeypatch.setattr(
        "app.services.providers.manager.probe_claude_cli",
        lambda *_a, **_kw: LocalProbeResult(provider_id="claude_cli", detected=False, ready=False),
    )
    monkeypatch.setattr(
        "app.services.providers.manager.probe_codex_cli",
        lambda *_a, **_kw: LocalProbeResult(provider_id="codex_cli", detected=False, ready=False),
    )
    monkeypatch.setattr(
        "app.services.providers.manager.probe_gemini_cli",
        lambda *_a, **_kw: LocalProbeResult(provider_id="gemini_cli", detected=False, ready=False),
    )
    monkeypatch.setattr(
        "app.services.providers.manager.probe_ollama",
        lambda *_a, **_kw: LocalProbeResult(provider_id="ollama", detected=False, ready=False),
    )

    mgr = ProviderManager(auto_detect=True)
    assert mgr.active_provider_id == "antigravity_cli"
    assert mgr.model == "gemini-4-neon"
    overview = mgr.get_overview()
    assert overview.detected_count == 1
    assert len(overview.providers) == 8

    # Switch to Anthropic API cleanly
    updated = mgr.select_provider(
        provider_id="anthropic_api",
        model="claude-opus-5-5",
        api_key="sk-ant-123456789",
    )
    assert updated.active_provider_id == "anthropic_api"
    assert updated.active_model == "claude-opus-5-5"
    assert updated.active_ready is True


def _tailor_kwargs():
    return dict(
        raw_cv_text="Jane Doe. Python engineer.",
        work_history_notes=None,
        job_title="Senior Software Engineer",
        company="Acme",
        description_text="Python, FastAPI",
        ats_evaluation=None,
        output_format="latex",
        raw_cv_source=r"\documentclass{article}\begin{document}Jane\end{document}",
    )


def test_tailor_resume_latex_retries_when_model_returns_markdown(monkeypatch):
    from app.schemas import TailoredResumeResult

    mgr = ProviderManager(auto_detect=False)
    latex = "```latex\n" + r"\documentclass{article}\begin{document}Jane\end{document}" + "\n```"
    replies = iter(["# Jane Doe\n- Python", latex])
    prompts: list[str] = []

    def fake_generate(*, system_instruction, prompt, schema, temperature):
        prompts.append(prompt)
        return TailoredResumeResult(tailored_resume_markdown=next(replies), change_summary="x")

    monkeypatch.setattr(mgr, "_generate_active", fake_generate)
    result = mgr.tailor_resume(**_tailor_kwargs())

    assert len(prompts) == 2
    assert "REQUIRED OUTPUT FORMAT" in prompts[0]
    assert result.tailored_resume_markdown.startswith(r"\documentclass")
    assert "```" not in result.tailored_resume_markdown


def test_tailor_resume_latex_raises_instead_of_saving_markdown(monkeypatch):
    import pytest

    from app.schemas import TailoredResumeResult
    from app.services.providers.adapters import ProviderExecutionError

    mgr = ProviderManager(auto_detect=False)
    monkeypatch.setattr(
        mgr,
        "_generate_active",
        lambda **_: TailoredResumeResult(tailored_resume_markdown="# Jane\n- Python", change_summary="x"),
    )
    with pytest.raises(ProviderExecutionError):
        mgr.tailor_resume(**_tailor_kwargs())
