"""Complete model catalogs and metadata for all supported local and cloud LLM providers."""

from __future__ import annotations

from dataclasses import dataclass

from app.schemas import ProviderModelOption


@dataclass(frozen=True)
class ProviderMetadata:
    id: str
    name: str
    kind: str  # "local_cli" | "local_service" | "cloud_api"
    default_model: str
    install_hint: str


PROVIDER_DEFINITIONS: dict[str, ProviderMetadata] = {
    "antigravity_cli": ProviderMetadata(
        id="antigravity_cli",
        name="Google Antigravity (agy CLI)",
        kind="local_cli",
        default_model="gemini-4-neon-high",
        install_hint="Install Google Antigravity CLI (`agy`) and sign in with your Google account.",
    ),
    "claude_cli": ProviderMetadata(
        id="claude_cli",
        name="Claude Code CLI (claude)",
        kind="local_cli",
        default_model="claude-sonnet-5-5",
        install_hint="Install Claude Code (`npm i -g @anthropic-ai/claude-code`) and run `claude auth login`.",
    ),
    "codex_cli": ProviderMetadata(
        id="codex_cli",
        name="OpenAI Codex CLI (codex)",
        kind="local_cli",
        default_model="gpt-6.2-sol",
        install_hint="Install Codex CLI (`npm i -g @openai/codex`) and run `codex login`.",
    ),
    "gemini_cli": ProviderMetadata(
        id="gemini_cli",
        name="Google Gemini CLI (gemini)",
        kind="local_cli",
        default_model="gemini-3.8-flash",
        install_hint="Install Gemini CLI (`npm i -g @google/gemini-cli`) and sign in locally.",
    ),
    "ollama": ProviderMetadata(
        id="ollama",
        name="Ollama (Local Models)",
        kind="local_service",
        default_model="qwen2.5:14b",
        install_hint="Install Ollama (https://ollama.com) and run `ollama serve` with a pulled model.",
    ),
    "gemini_api": ProviderMetadata(
        id="gemini_api",
        name="Google Gemini API",
        kind="cloud_api",
        default_model="gemini-3.8-flash",
        install_hint="Provide GEMINI_API_KEY from Google AI Studio.",
    ),
    "anthropic_api": ProviderMetadata(
        id="anthropic_api",
        name="Anthropic Claude API",
        kind="cloud_api",
        default_model="claude-sonnet-5-5",
        install_hint="Provide ANTHROPIC_API_KEY from console.anthropic.com.",
    ),
    "openai_api": ProviderMetadata(
        id="openai_api",
        name="OpenAI / Compatible API",
        kind="cloud_api",
        default_model="gpt-6.2-sol",
        install_hint="Provide OPENAI_API_KEY (or set an OpenAI-compatible base URL such as OpenRouter/LM Studio).",
    ),
}

PROVIDER_ORDER: list[str] = [
    "antigravity_cli",
    "claude_cli",
    "codex_cli",
    "gemini_cli",
    "ollama",
    "gemini_api",
    "anthropic_api",
    "openai_api",
]


def _opt(mid: str, label: str, family: str, tier: str) -> ProviderModelOption:
    return ProviderModelOption(id=mid, label=label, family=family, tier=tier, live_discovered=False)


ANTIGRAVITY_MODELS: list[ProviderModelOption] = [
    _opt("gemini-4-neon-high", "Gemini 4 Neon (High)", "Gemini 4", "Flagship"),
    _opt("gemini-4-neon-xhigh", "Gemini 4 Neon (XHigh)", "Gemini 4", "Frontier"),
    _opt("gemini-4-neon-medium", "Gemini 4 Neon (Medium)", "Gemini 4", "Balanced"),
    _opt("gemini-4-neon-low", "Gemini 4 Neon (Low)", "Gemini 4", "Fast"),
    _opt("gemini-4-carbon-high", "Gemini 4 Carbon (High)", "Gemini 4", "Deep Reasoning"),
    _opt("gemini-4-carbon-medium", "Gemini 4 Carbon (Medium)", "Gemini 4", "Reasoning"),
    _opt("gemini-4-carbon-low", "Gemini 4 Carbon (Low)", "Gemini 4", "Reasoning Fast"),
    _opt("gemini-4-argon-high", "Gemini 4 Argon (High)", "Gemini 4", "Pro High"),
    _opt("gemini-4-argon-medium", "Gemini 4 Argon (Medium)", "Gemini 4", "Pro Medium"),
    _opt("gemini-4-argon-low", "Gemini 4 Argon (Low)", "Gemini 4", "Pro Low"),
    _opt("gemini-4-hydrogen-xhigh", "Gemini 4 Hydrogen (XHigh)", "Gemini 4", "Speed XHigh"),
    _opt("gemini-4-hydrogen-high", "Gemini 4 Hydrogen (High)", "Gemini 4", "Speed High"),
    _opt("gemini-4-hydrogen-medium", "Gemini 4 Hydrogen (Medium)", "Gemini 4", "Speed Medium"),
    _opt("gemini-4-hydrogen-low", "Gemini 4 Hydrogen (Low)", "Gemini 4", "Speed Low"),
    _opt("gemini-pro-orchestrator-neon", "Orchestrator (Neon)", "Orchestrator", "Agent"),
    _opt("gemini-pro-orchestrator", "Orchestrator (Carbon)", "Orchestrator", "Agent"),
    _opt("gemini-pro-orchestrator-argon", "Orchestrator (Argon)", "Orchestrator", "Agent"),
    _opt("gemini-3.8-flash-high", "Gemini 3.8 Flash (High)", "Gemini 3.8", "Thinking High"),
    _opt("gemini-3.8-flash-medium", "Gemini 3.8 Flash (Medium)", "Gemini 3.8", "Thinking Medium"),
    _opt("gemini-3.8-flash-low", "Gemini 3.8 Flash (Low)", "Gemini 3.8", "Thinking Low"),
    _opt("claude-opus-5-5-high", "Claude Opus 5.5 (High)", "Claude 5.5", "Frontier"),
    _opt("claude-opus-5-5-medium", "Claude Opus 5.5 (Medium)", "Claude 5.5", "Frontier"),
    _opt("claude-opus-5-5-low", "Claude Opus 5.5 (Low)", "Claude 5.5", "Frontier Fast"),
    _opt("claude-sonnet-5-5-high", "Claude Sonnet 5.5 (High)", "Claude 5.5", "Balanced"),
    _opt("claude-sonnet-5-5-medium", "Claude Sonnet 5.5 (Medium)", "Claude 5.5", "Balanced"),
    _opt("claude-sonnet-5-5-low", "Claude Sonnet 5.5 (Low)", "Claude 5.5", "Fast"),
    _opt("gpt-oss-120b-medium", "GPT-OSS 120B (Medium)", "Open Weights", "120B"),
]

CLAUDE_COMMON_MODELS: list[ProviderModelOption] = [
    _opt("claude-opus-5-5", "Claude Opus 5.5", "Claude 5.5", "Frontier"),
    _opt("claude-fable-5-2", "Claude Fable 5.2", "Claude 5", "Deep Reasoning"),
    _opt("claude-sonnet-5-5", "Claude Sonnet 5.5", "Claude 5.5", "Balanced"),
    _opt("claude-haiku-5-5", "Claude Haiku 5.5", "Claude 5.5", "Fast"),
    _opt("claude-opus-4-6", "Claude Opus 4.6", "Claude 4.6", "Legacy Frontier"),
    _opt("claude-sonnet-4-6", "Claude Sonnet 4.6", "Claude 4.6", "Legacy Balanced"),
    _opt("claude-haiku-4-5", "Claude Haiku 4.5", "Claude 4.5", "Legacy Fast"),
    _opt("claude-3-7-sonnet-latest", "Claude 3.7 Sonnet", "Claude 3.7", "Legacy"),
    _opt("claude-3-5-sonnet-latest", "Claude 3.5 Sonnet", "Claude 3.5", "Legacy"),
]

CLAUDE_CLI_MODELS: list[ProviderModelOption] = [
    _opt("sonnet", "CLI Alias: sonnet (Latest Sonnet)", "CLI Alias", "Default"),
    _opt("opus", "CLI Alias: opus (Latest Opus)", "CLI Alias", "Frontier"),
    _opt("haiku", "CLI Alias: haiku (Latest Haiku)", "CLI Alias", "Fast"),
    *CLAUDE_COMMON_MODELS,
]

OPENAI_COMMON_MODELS: list[ProviderModelOption] = [
    _opt("gpt-6.2-astra", "GPT-6.2 Astra", "GPT-6", "Frontier Reasoning"),
    _opt("gpt-6.2-sol", "GPT-6.2 Sol", "GPT-6", "Balanced Flagship"),
    _opt("gpt-6.1-terra", "GPT-6.1 Terra", "GPT-6", "Multimodal / Fast"),
    _opt("gpt-6-luna", "GPT-6 Luna", "GPT-6", "High-Volume Fast"),
    _opt("gpt-5.3-codex", "GPT-5.3 Codex", "GPT-5 Codex", "Agentic Coding"),
    _opt("gpt-5.2-codex", "GPT-5.2 Codex", "GPT-5 Codex", "Coding"),
    _opt("gpt-5.1-codex", "GPT-5.1 Codex", "GPT-5 Codex", "Coding"),
    _opt("gpt-5", "GPT-5", "GPT-5", "General"),
    _opt("gpt-5-mini", "GPT-5 Mini", "GPT-5", "Fast"),
    _opt("o3", "o3", "o-series", "Reasoning"),
    _opt("o4-mini", "o4-mini", "o-series", "Fast Reasoning"),
    _opt("gpt-4.1", "GPT-4.1", "GPT-4.1", "Legacy Flagship"),
    _opt("gpt-4.1-mini", "GPT-4.1 Mini", "GPT-4.1", "Legacy Fast"),
    _opt("gpt-4o", "GPT-4o", "GPT-4o", "Legacy Multimodal"),
]

GEMINI_COMMON_MODELS: list[ProviderModelOption] = [
    _opt("gemini-4-carbon", "Gemini 4 Carbon", "Gemini 4", "Frontier Reasoning"),
    _opt("gemini-4-neon", "Gemini 4 Neon", "Gemini 4", "Balanced Flagship"),
    _opt("gemini-4-argon", "Gemini 4 Argon", "Gemini 4", "Pro / High"),
    _opt("gemini-4-hydrogen", "Gemini 4 Hydrogen", "Gemini 4", "Fast"),
    _opt("gemini-3.8-flash", "Gemini 3.8 Flash", "Gemini 3.8", "Default Fast"),
    _opt("gemini-3.5-flash-lite", "Gemini 3.5 Flash-Lite", "Gemini 3.5", "Ultra-Fast"),
    _opt("gemini-3.1-pro-preview", "Gemini 3.1 Pro Preview", "Gemini 3.1", "Preview"),
    _opt("gemini-2.5-pro", "Gemini 2.5 Pro", "Gemini 2.5", "Stable Pro"),
    _opt("gemini-2.5-flash", "Gemini 2.5 Flash", "Gemini 2.5", "Stable Flash"),
    _opt("gemini-2.5-flash-lite", "Gemini 2.5 Flash-Lite", "Gemini 2.5", "Lite"),
    _opt("gemini-2.0-flash", "Gemini 2.0 Flash", "Gemini 2.0", "Legacy"),
]

OLLAMA_FALLBACK_MODELS: list[ProviderModelOption] = [
    _opt("qwen2.5:14b", "Qwen 2.5 14B (example)", "Local", "Balanced"),
    _opt("llama3.3:latest", "Llama 3.3 (example)", "Local", "General"),
    _opt("deepseek-r1:14b", "DeepSeek R1 14B (example)", "Local", "Reasoning"),
    _opt("gemma3:12b", "Gemma 3 12B (example)", "Local", "Fast"),
]

CURATED_CATALOGS: dict[str, list[ProviderModelOption]] = {
    "antigravity_cli": ANTIGRAVITY_MODELS,
    "claude_cli": CLAUDE_CLI_MODELS,
    "anthropic_api": CLAUDE_COMMON_MODELS,
    "codex_cli": OPENAI_COMMON_MODELS,
    "openai_api": OPENAI_COMMON_MODELS,
    "gemini_cli": GEMINI_COMMON_MODELS,
    "gemini_api": GEMINI_COMMON_MODELS,
    "ollama": OLLAMA_FALLBACK_MODELS,
}


def merge_model_lists(
    live_models: list[ProviderModelOption] | None,
    curated_models: list[ProviderModelOption],
) -> list[ProviderModelOption]:
    """Merge live-discovered models with curated catalog, keeping live models first."""
    seen: dict[str, ProviderModelOption] = {}
    ordered: list[ProviderModelOption] = []

    for item in live_models or []:
        mid = item.id.strip()
        if not mid or mid in seen:
            continue
        flagged = ProviderModelOption(
            id=mid,
            label=item.label or mid,
            family=item.family or "Live",
            tier=item.tier or "Account Live",
            live_discovered=True,
        )
        seen[mid] = flagged
        ordered.append(flagged)

    for item in curated_models:
        if item.id in seen:
            continue
        seen[item.id] = item
        ordered.append(item)

    return ordered
