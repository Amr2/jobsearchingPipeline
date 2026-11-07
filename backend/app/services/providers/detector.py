"""Safe local CLI & local service detection (T3Code-style discovery)."""

from __future__ import annotations

from dataclasses import dataclass, field
import os
from pathlib import Path
import re
import shutil
import subprocess

import httpx

from app.schemas import ProviderModelOption


@dataclass
class LocalProbeResult:
    provider_id: str
    detected: bool
    ready: bool
    executable_path: str | None = None
    base_url: str | None = None
    status_text: str = "Not found"
    auth_detail: str | None = None
    live_models: list[ProviderModelOption] = field(default_factory=list)


def _candidate_bin_dirs() -> list[Path]:
    dirs: list[Path] = []
    env = os.environ
    for raw in (
        env.get("APPDATA", ""),
        env.get("LOCALAPPDATA", ""),
        env.get("USERPROFILE", ""),
        env.get("HOME", ""),
    ):
        if not raw:
            continue
        base = Path(raw)
        if raw == env.get("APPDATA"):
            dirs.append(base / "npm")
        elif raw == env.get("LOCALAPPDATA"):
            dirs.extend(
                [
                    base / "Programs" / "Antigravity",
                    base / "Programs" / "Antigravity" / "resources" / "app" / "bin",
                    base / "Programs" / "Antigravity" / "bin",
                    base / "Programs" / "Ollama",
                    base / "Microsoft" / "WinGet" / "Links",
                ]
            )
        else:
            dirs.extend(
                [
                    base / ".local" / "bin",
                    base / ".claude" / "local",
                    base / ".cargo" / "bin",
                    base / ".npm-global" / "bin",
                ]
            )
    return dirs


def find_executable(
    names: tuple[str, ...],
    custom_path: str | None = None,
) -> str | None:
    """Resolve an executable from custom path, PATH, or common Windows/Unix user bin folders."""
    if custom_path and custom_path.strip():
        p = Path(custom_path.strip().strip('"'))
        if p.is_file():
            return str(p)
        resolved = shutil.which(custom_path.strip())
        if resolved:
            return resolved

    for name in names:
        resolved = shutil.which(name)
        if resolved:
            return resolved

    exts = (".exe", ".cmd", ".bat", "") if os.name == "nt" else ("",)
    for folder in _candidate_bin_dirs():
        if not folder.is_dir():
            continue
        for name in names:
            for ext in exts:
                candidate = folder / f"{name}{ext}"
                if candidate.is_file():
                    return str(candidate)
    return None


def _run_probe(cmd: list[str], timeout: float = 4.0) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
        return proc.returncode, (proc.stdout or "").strip(), (proc.stderr or "").strip()
    except subprocess.TimeoutExpired:
        return 124, "", "Probe timed out"
    except Exception as exc:
        return 1, "", str(exc)


def parse_agy_models_output(raw_output: str) -> list[ProviderModelOption]:
    """Parse tab- or column-separated `agy models` output into ProviderModelOption items."""
    models: list[ProviderModelOption] = []
    seen: set[str] = set()
    for line in raw_output.splitlines():
        clean = line.strip()
        if not clean or clean.startswith(("#", "-", "=")):
            continue
        lower = clean.lower()
        if lower.startswith(("fetching ", "model", "slug", "name\t", "id\t")) and "gemini" not in lower and "claude" not in lower:
            continue

        if "\t" in clean:
            parts = [p.strip() for p in clean.split("\t") if p.strip()]
        else:
            parts = [p.strip() for p in re.split(r"\s{2,}", clean) if p.strip()]
            if len(parts) == 1 and " " in clean:
                parts = clean.split(None, 1)

        slug = parts[0].strip() if parts else ""
        if not slug or not re.match(r"^[a-zA-Z0-9._:/-]+$", slug):
            continue
        if slug in seen:
            continue
        seen.add(slug)
        label = parts[1].strip() if len(parts) > 1 else slug
        tier = parts[2].strip() if len(parts) > 2 else "Antigravity"
        family = "Claude" if "claude" in slug.lower() else ("Gemini" if "gemini" in slug.lower() else "Antigravity")
        models.append(
            ProviderModelOption(
                id=slug,
                label=label,
                family=family,
                tier=tier,
                live_discovered=True,
            )
        )
    return models


def probe_antigravity_cli(custom_path: str | None = None) -> LocalProbeResult:
    """Detect local Google Antigravity CLI (`agy`) and discover account-authorized models."""
    exe = find_executable(("agy", "antigravity"), custom_path=custom_path)
    if not exe:
        return LocalProbeResult(
            provider_id="antigravity_cli",
            detected=False,
            ready=False,
            status_text="Not found on PATH",
        )

    code, out, err = _run_probe([exe, "models"], timeout=8.0)
    live_models = parse_agy_models_output(out) if code == 0 and out else []
    if live_models:
        return LocalProbeResult(
            provider_id="antigravity_cli",
            detected=True,
            ready=True,
            executable_path=exe,
            status_text=f"Connected ({len(live_models)} models)",
            auth_detail="Authenticated Antigravity CLI session",
            live_models=live_models,
        )

    v_code, v_out, v_err = _run_probe([exe, "--version"], timeout=3.5)
    combined = (out or err or v_out or v_err or "").lower()
    auth_blocked = any(tok in combined for tok in ("login", "sign in", "authenticate", "unauthorized"))
    ready = v_code == 0 and not auth_blocked
    detail = v_out or err or ("Sign in via `agy`" if auth_blocked else "CLI installed")
    return LocalProbeResult(
        provider_id="antigravity_cli",
        detected=True,
        ready=ready,
        executable_path=exe,
        status_text="Ready" if ready else "Needs sign-in",
        auth_detail=detail[:240],
        live_models=live_models,
    )


def probe_claude_cli(custom_path: str | None = None) -> LocalProbeResult:
    """Detect local Claude Code CLI (`claude`)."""
    exe = find_executable(("claude",), custom_path=custom_path)
    if not exe:
        return LocalProbeResult(
            provider_id="claude_cli",
            detected=False,
            ready=False,
            status_text="Not found on PATH",
        )

    v_code, v_out, v_err = _run_probe([exe, "--version"], timeout=3.5)
    a_code, a_out, a_err = _run_probe([exe, "auth", "status"], timeout=3.5)
    combined = f"{a_out}\n{a_err}".lower()
    if a_code == 0 and ("logged in" in combined or "authenticated" in combined or "true" in combined):
        return LocalProbeResult(
            provider_id="claude_cli",
            detected=True,
            ready=True,
            executable_path=exe,
            status_text="Ready",
            auth_detail=(a_out or v_out)[:240],
        )
    if "not logged in" in combined or "unauthenticated" in combined:
        return LocalProbeResult(
            provider_id="claude_cli",
            detected=True,
            ready=False,
            executable_path=exe,
            status_text="Needs `claude auth login`",
            auth_detail=(a_out or a_err or v_out)[:240],
        )
    ready = v_code == 0
    return LocalProbeResult(
        provider_id="claude_cli",
        detected=True,
        ready=ready,
        executable_path=exe,
        status_text="Detected" if ready else "Installed (check CLI)",
        auth_detail=(v_out or v_err or "Claude Code CLI found")[:240],
    )


def probe_codex_cli(custom_path: str | None = None) -> LocalProbeResult:
    """Detect local OpenAI Codex CLI (`codex`) and check `codex login status`."""
    exe = find_executable(("codex",), custom_path=custom_path)
    if not exe:
        return LocalProbeResult(
            provider_id="codex_cli",
            detected=False,
            ready=False,
            status_text="Not found on PATH",
        )

    v_code, v_out, v_err = _run_probe([exe, "--version"], timeout=3.5)
    l_code, l_out, l_err = _run_probe([exe, "login", "status"], timeout=3.5)
    combined = f"{l_out}\n{l_err}".lower()
    if l_code == 0 and ("logged in" in combined or "chatgpt" in combined or "api key" in combined):
        return LocalProbeResult(
            provider_id="codex_cli",
            detected=True,
            ready=True,
            executable_path=exe,
            status_text="Ready",
            auth_detail=(l_out or v_out)[:240],
        )
    if "not logged in" in combined:
        return LocalProbeResult(
            provider_id="codex_cli",
            detected=True,
            ready=False,
            executable_path=exe,
            status_text="Needs `codex login`",
            auth_detail=(l_out or l_err or v_out)[:240],
        )
    ready = v_code == 0
    return LocalProbeResult(
        provider_id="codex_cli",
        detected=True,
        ready=ready,
        executable_path=exe,
        status_text="Detected" if ready else "Installed (check CLI)",
        auth_detail=(v_out or v_err or "Codex CLI found")[:240],
    )


def probe_gemini_cli(custom_path: str | None = None) -> LocalProbeResult:
    """Detect local Google Gemini CLI (`gemini`)."""
    exe = find_executable(("gemini",), custom_path=custom_path)
    if not exe:
        return LocalProbeResult(
            provider_id="gemini_cli",
            detected=False,
            ready=False,
            status_text="Not found on PATH",
        )

    v_code, v_out, v_err = _run_probe([exe, "--version"], timeout=3.5)
    ready = v_code == 0
    return LocalProbeResult(
        provider_id="gemini_cli",
        detected=True,
        ready=ready,
        executable_path=exe,
        status_text="Ready" if ready else "Installed (check CLI)",
        auth_detail=(v_out or v_err or "Gemini CLI found")[:240],
    )


def probe_ollama(base_url: str = "http://localhost:11434") -> LocalProbeResult:
    """Detect local Ollama daemon and fetch installed models from /api/tags."""
    clean_url = (base_url or "http://localhost:11434").rstrip("/")
    try:
        with httpx.Client(timeout=1.5) as client:
            resp = client.get(f"{clean_url}/api/tags")
            resp.raise_for_status()
            payload = resp.json()
    except Exception:
        return LocalProbeResult(
            provider_id="ollama",
            detected=False,
            ready=False,
            base_url=clean_url,
            status_text="Service offline",
        )

    models: list[ProviderModelOption] = []
    for item in payload.get("models") or []:
        name = (item.get("name") or item.get("model") or "").strip()
        if not name:
            continue
        size_gb = item.get("size")
        tier = f"{round(size_gb / 1e9, 1)} GB" if isinstance(size_gb, (int, float)) and size_gb > 0 else "Local"
        models.append(
            ProviderModelOption(
                id=name,
                label=name,
                family="Ollama",
                tier=tier,
                live_discovered=True,
            )
        )

    ready = len(models) > 0
    return LocalProbeResult(
        provider_id="ollama",
        detected=True,
        ready=ready,
        base_url=clean_url,
        status_text=f"Running ({len(models)} models)" if ready else "Running (no models pulled)",
        auth_detail=f"Local daemon at {clean_url}",
        live_models=models,
    )
