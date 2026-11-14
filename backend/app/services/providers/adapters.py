"""Provider adapters for local CLIs (Antigravity, Claude, Codex, Gemini), Ollama, and Cloud APIs."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
from typing import Any, TypeVar

from google import genai
from google.genai import types
import httpx
from pydantic import BaseModel

from app.schemas import ProviderModelOption
from app.services.providers.detector import parse_agy_models_output

T = TypeVar("T", bound=BaseModel)


class ProviderConfigError(RuntimeError):
    """Raised when the active LLM provider lacks required credentials or binary."""


class ProviderExecutionError(RuntimeError):
    """Raised when an LLM provider invocation or JSON parse fails."""


def extract_json_from_text(raw: str) -> str:
    """Extract a JSON object payload from raw text or fenced markdown code blocks."""
    cleaned = (raw or "").strip()
    if not cleaned:
        raise ProviderExecutionError("Provider returned an empty response.")

    fence = re.search(r"```(?:json)?\s*\n?(\{.*\})\s*```", cleaned, re.DOTALL | re.IGNORECASE)
    if fence:
        return fence.group(1).strip()

    first = cleaned.find("{")
    last = cleaned.rfind("}")
    if first != -1 and last != -1 and last > first:
        return cleaned[first : last + 1]
    return cleaned


def _schema_prompt_block(schema: type[BaseModel]) -> str:
    return json.dumps(schema.model_json_schema(), indent=2)


def _run_cli(
    cmd: list[str],
    *,
    stdin_text: str | None = None,
    timeout: float = 120.0,
) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(
            cmd,
            input=stdin_text,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
        return proc.returncode, (proc.stdout or "").strip(), (proc.stderr or "").strip()
    except subprocess.TimeoutExpired as exc:
        raise ProviderExecutionError(f"CLI command timed out after {int(timeout)}s: {cmd[0]}") from exc
    except FileNotFoundError as exc:
        raise ProviderConfigError(f"CLI executable not found: {cmd[0]}") from exc


def _validate_structured_envelope(stdout: str, schema: type[T], provider_name: str) -> T:
    """Parse CLI `--output-format json` envelope or raw JSON output into `schema`."""
    try:
        envelope = json.loads(extract_json_from_text(stdout))
    except Exception:
        return schema.model_validate_json(extract_json_from_text(stdout))

    if isinstance(envelope, dict):
        if envelope.get("status") in ("ERROR", "FAILED") and envelope.get("error"):
            raise ProviderExecutionError(f"{provider_name} error: {envelope['error']}")
        if envelope.get("is_error") and envelope.get("result"):
            raise ProviderExecutionError(f"{provider_name} error: {envelope['result']}")

        if isinstance(envelope.get("structured_output"), dict):
            return schema.model_validate(envelope["structured_output"])

        for key in ("response", "result", "message", "output"):
            val = envelope.get(key)
            if isinstance(val, dict):
                return schema.model_validate(val)
            if isinstance(val, str) and val.strip():
                return schema.model_validate_json(extract_json_from_text(val))

        return schema.model_validate(envelope)

    raise ProviderExecutionError(f"Unexpected JSON structure from {provider_name}.")


class BaseAdapter:
    provider_id: str = ""

    def generate_structured(
        self,
        *,
        system_instruction: str,
        prompt: str,
        schema: type[T],
        model: str,
        temperature: float = 0.2,
    ) -> T:
        raise NotImplementedError

    def test_connection(self, model: str) -> tuple[bool, float, str]:
        raise NotImplementedError

    def fetch_live_models(self) -> list[ProviderModelOption]:
        return []


class AntigravityCLIAdapter(BaseAdapter):
    """Drives the local Google Antigravity CLI (`agy`)."""

    provider_id = "antigravity_cli"

    def __init__(self, executable_path: str | None = None):
        self.executable_path = executable_path

    def _exe(self) -> str:
        if not self.executable_path:
            raise ProviderConfigError(
                "Antigravity CLI (`agy`) was not detected locally. Install `agy` or select another provider."
            )
        return self.executable_path

    def fetch_live_models(self) -> list[ProviderModelOption]:
        if not self.executable_path:
            return []
        try:
            code, out, _err = _run_cli([self.executable_path, "models"], timeout=10.0)
            if code == 0 and out:
                return parse_agy_models_output(out)
        except Exception:
            pass
        return []

    def test_connection(self, model: str) -> tuple[bool, float, str]:
        exe = self._exe()
        t0 = time.perf_counter()
        code, out, err = _run_cli(
            [
                exe,
                "-p",
                "Reply with OK.",
                "--model",
                model,
                "--output-format",
                "json",
                "--disable-slash-commands",
            ],
            timeout=35.0,
        )
        elapsed = round((time.perf_counter() - t0) * 1000.0, 1)
        if code != 0:
            raise ProviderExecutionError(f"agy failed ({code}): {err or out}")
        return True, elapsed, f"Antigravity CLI responded via {model}"

    def generate_structured(
        self,
        *,
        system_instruction: str,
        prompt: str,
        schema: type[T],
        model: str,
        temperature: float = 0.2,
    ) -> T:
        exe = self._exe()
        # Keep CLI argument comfortably below Windows CreateProcess 32KB command-line limit.
        combined_prompt = (
            f"SYSTEM INSTRUCTIONS:\n{system_instruction[:6000]}\n\n"
            f"TASK:\n{prompt[:18000]}\n\n"
            "Return valid JSON strictly matching the attached JSON schema."
        )
        schema_fd, schema_path = tempfile.mkstemp(suffix=".json", prefix="agy_schema_")
        try:
            with os.fdopen(schema_fd, "w", encoding="utf-8") as fh:
                json.dump(schema.model_json_schema(), fh)
            code, out, err = _run_cli(
                [
                    exe,
                    "-p",
                    combined_prompt,
                    "--model",
                    model,
                    "--output-format",
                    "json",
                    "--disable-slash-commands",
                    "--json-schema",
                    schema_path,
                ],
                timeout=120.0,
            )
            if code != 0:
                raise ProviderExecutionError(f"Antigravity CLI failed ({code}): {err or out}")
            return _validate_structured_envelope(out, schema, "Antigravity CLI")
        finally:
            try:
                Path(schema_path).unlink(missing_ok=True)
            except Exception:
                pass


class ClaudeCLIAdapter(BaseAdapter):
    """Drives the local Claude Code CLI (`claude`)."""

    provider_id = "claude_cli"

    def __init__(self, executable_path: str | None = None):
        self.executable_path = executable_path

    def _exe(self) -> str:
        if not self.executable_path:
            raise ProviderConfigError(
                "Claude Code CLI (`claude`) was not detected locally. Install it or choose another provider."
            )
        return self.executable_path

    def test_connection(self, model: str) -> tuple[bool, float, str]:
        exe = self._exe()
        t0 = time.perf_counter()
        code, out, err = _run_cli(
            [exe, "-p", "--model", model, "--output-format", "json"],
            stdin_text="Reply with OK.",
            timeout=35.0,
        )
        elapsed = round((time.perf_counter() - t0) * 1000.0, 1)
        if code != 0:
            raise ProviderExecutionError(f"claude CLI failed ({code}): {err or out}")
        return True, elapsed, f"Claude Code CLI responded via {model}"

    def generate_structured(
        self,
        *,
        system_instruction: str,
        prompt: str,
        schema: type[T],
        model: str,
        temperature: float = 0.2,
    ) -> T:
        exe = self._exe()
        schema_str = json.dumps(schema.model_json_schema())
        full_prompt = f"{system_instruction}\n\n---\n\n{prompt}"
        code, out, err = _run_cli(
            [
                exe,
                "-p",
                "--model",
                model,
                "--output-format",
                "json",
                "--json-schema",
                schema_str,
            ],
            stdin_text=full_prompt,
            timeout=120.0,
        )
        if code != 0:
            raise ProviderExecutionError(f"Claude Code CLI failed ({code}): {err or out}")
        return _validate_structured_envelope(out, schema, "Claude Code CLI")


class CodexCLIAdapter(BaseAdapter):
    """Drives the local OpenAI Codex CLI (`codex exec`)."""

    provider_id = "codex_cli"

    def __init__(self, executable_path: str | None = None):
        self.executable_path = executable_path

    def _exe(self) -> str:
        if not self.executable_path:
            raise ProviderConfigError(
                "OpenAI Codex CLI (`codex`) was not detected locally. Install it or choose another provider."
            )
        return self.executable_path

    def test_connection(self, model: str) -> tuple[bool, float, str]:
        exe = self._exe()
        t0 = time.perf_counter()
        out_fd, out_path = tempfile.mkstemp(suffix=".txt", prefix="codex_test_")
        os.close(out_fd)
        try:
            code, out, err = _run_cli(
                [exe, "exec", "-", "--model", model, "--output-last-message", out_path],
                stdin_text="Reply with OK.",
                timeout=35.0,
            )
            elapsed = round((time.perf_counter() - t0) * 1000.0, 1)
            if code != 0:
                raise ProviderExecutionError(f"codex exec failed ({code}): {err or out}")
            return True, elapsed, f"Codex CLI responded via {model}"
        finally:
            Path(out_path).unlink(missing_ok=True)

    def generate_structured(
        self,
        *,
        system_instruction: str,
        prompt: str,
        schema: type[T],
        model: str,
        temperature: float = 0.2,
    ) -> T:
        exe = self._exe()
        schema_fd, schema_path = tempfile.mkstemp(suffix=".json", prefix="codex_schema_")
        out_fd, out_path = tempfile.mkstemp(suffix=".json", prefix="codex_out_")
        os.close(out_fd)
        try:
            with os.fdopen(schema_fd, "w", encoding="utf-8") as fh:
                json.dump(schema.model_json_schema(), fh)
            full_prompt = f"{system_instruction}\n\n---\n\n{prompt}"
            code, out, err = _run_cli(
                [
                    exe,
                    "exec",
                    "-",
                    "--model",
                    model,
                    "--output-schema",
                    schema_path,
                    "--output-last-message",
                    out_path,
                ],
                stdin_text=full_prompt,
                timeout=120.0,
            )
            if code != 0:
                raise ProviderExecutionError(f"Codex CLI failed ({code}): {err or out}")
            msg_text = Path(out_path).read_text(encoding="utf-8", errors="replace").strip()
            raw = msg_text or out
            return schema.model_validate_json(extract_json_from_text(raw))
        finally:
            Path(schema_path).unlink(missing_ok=True)
            Path(out_path).unlink(missing_ok=True)


class GeminiCLIAdapter(BaseAdapter):
    """Drives the local Google Gemini CLI (`gemini`)."""

    provider_id = "gemini_cli"

    def __init__(self, executable_path: str | None = None):
        self.executable_path = executable_path

    def _exe(self) -> str:
        if not self.executable_path:
            raise ProviderConfigError(
                "Gemini CLI (`gemini`) was not detected locally. Install it or choose another provider."
            )
        return self.executable_path

    def test_connection(self, model: str) -> tuple[bool, float, str]:
        exe = self._exe()
        t0 = time.perf_counter()
        code, out, err = _run_cli(
            [exe, "-p", "", "--model", model, "--output-format", "json"],
            stdin_text="Reply with OK.",
            timeout=35.0,
        )
        elapsed = round((time.perf_counter() - t0) * 1000.0, 1)
        if code != 0:
            raise ProviderExecutionError(f"gemini CLI failed ({code}): {err or out}")
        return True, elapsed, f"Gemini CLI responded via {model}"

    def generate_structured(
        self,
        *,
        system_instruction: str,
        prompt: str,
        schema: type[T],
        model: str,
        temperature: float = 0.2,
    ) -> T:
        exe = self._exe()
        full_prompt = (
            f"{system_instruction}\n\n---\n\n{prompt}\n\n"
            f"Return ONLY valid JSON matching this schema:\n{_schema_prompt_block(schema)}"
        )
        code, out, err = _run_cli(
            [exe, "-p", "", "--model", model, "--output-format", "json"],
            stdin_text=full_prompt,
            timeout=120.0,
        )
        if code != 0:
            raise ProviderExecutionError(f"Gemini CLI failed ({code}): {err or out}")
        return _validate_structured_envelope(out, schema, "Gemini CLI")


class GeminiAPIAdapter(BaseAdapter):
    """Google Gemini API via official `google-genai` SDK."""

    provider_id = "gemini_api"

    def __init__(self, api_key: str = ""):
        self.api_key = api_key.strip()

    def _client(self) -> genai.Client:
        if not self.api_key:
            raise ProviderConfigError(
                "GEMINI_API_KEY is not configured. Enter your key in AI Providers or .env."
            )
        return genai.Client(api_key=self.api_key)

    def fetch_live_models(self) -> list[ProviderModelOption]:
        if not self.api_key:
            return []
        try:
            client = self._client()
            items: list[ProviderModelOption] = []
            for m in client.models.list():
                raw_name = getattr(m, "name", "") or ""
                mid = raw_name.replace("models/", "")
                if not mid or "gemini" not in mid.lower():
                    continue
                if any(skip in mid.lower() for skip in ("embedding", "imagen", "veo", "aqa", "tts")):
                    continue
                display = getattr(m, "display_name", "") or mid
                items.append(
                    ProviderModelOption(
                        id=mid,
                        label=display,
                        family="Gemini Live",
                        tier="Google API",
                        live_discovered=True,
                    )
                )
            return items
        except Exception:
            return []

    def test_connection(self, model: str) -> tuple[bool, float, str]:
        client = self._client()
        t0 = time.perf_counter()
        try:
            resp = client.models.generate_content(
                model=model,
                contents="Reply with OK.",
                config=types.GenerateContentConfig(temperature=0.0, max_output_tokens=16),
            )
            elapsed = round((time.perf_counter() - t0) * 1000.0, 1)
            reply = (resp.text or "").strip() or "OK"
            return True, elapsed, f"Connected to {model} ({reply})"
        except Exception as exc:
            raise ProviderExecutionError(f"Gemini API error ({model}): {exc}") from exc

    def generate_structured(
        self,
        *,
        system_instruction: str,
        prompt: str,
        schema: type[T],
        model: str,
        temperature: float = 0.2,
    ) -> T:
        client = self._client()
        try:
            response = client.models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=temperature,
                    response_mime_type="application/json",
                    response_schema=schema,
                ),
            )
        except Exception as exc:
            raise ProviderExecutionError(f"Gemini API call failed ({model}): {exc}") from exc

        if response.parsed is not None and isinstance(response.parsed, schema):
            return response.parsed

        text = (response.text or "").strip()
        return schema.model_validate_json(extract_json_from_text(text))


class AnthropicAPIAdapter(BaseAdapter):
    """Anthropic Claude REST API with tool-enforced structured JSON output."""

    provider_id = "anthropic_api"
    BASE_URL = "https://api.anthropic.com/v1"

    def __init__(self, api_key: str = ""):
        self.api_key = api_key.strip()

    def _headers(self) -> dict[str, str]:
        if not self.api_key:
            raise ProviderConfigError(
                "ANTHROPIC_API_KEY is not configured. Enter your key in AI Providers or .env."
            )
        return {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }

    def fetch_live_models(self) -> list[ProviderModelOption]:
        if not self.api_key:
            return []
        try:
            with httpx.Client(timeout=8.0) as client:
                resp = client.get(f"{self.BASE_URL}/models", headers=self._headers())
                resp.raise_for_status()
                data = resp.json().get("data") or []
            return [
                ProviderModelOption(
                    id=item["id"],
                    label=item.get("display_name") or item["id"],
                    family="Claude Live",
                    tier="Anthropic API",
                    live_discovered=True,
                )
                for item in data
                if item.get("id")
            ]
        except Exception:
            return []

    def test_connection(self, model: str) -> tuple[bool, float, str]:
        t0 = time.perf_counter()
        try:
            with httpx.Client(timeout=20.0) as client:
                resp = client.post(
                    f"{self.BASE_URL}/messages",
                    headers=self._headers(),
                    json={
                        "model": model,
                        "max_tokens": 24,
                        "messages": [{"role": "user", "content": "Reply with OK."}],
                    },
                )
                resp.raise_for_status()
            elapsed = round((time.perf_counter() - t0) * 1000.0, 1)
            return True, elapsed, f"Connected to Anthropic {model}"
        except ProviderConfigError:
            raise
        except Exception as exc:
            raise ProviderExecutionError(f"Anthropic API test failed ({model}): {exc}") from exc

    def generate_structured(
        self,
        *,
        system_instruction: str,
        prompt: str,
        schema: type[T],
        model: str,
        temperature: float = 0.2,
    ) -> T:
        json_schema = schema.model_json_schema()
        payload = {
            "model": model,
            "max_tokens": 4096,
            "temperature": temperature,
            "system": system_instruction,
            "messages": [{"role": "user", "content": prompt}],
            "tools": [
                {
                    "name": "emit_structured_result",
                    "description": "Emit the final structured JSON result.",
                    "input_schema": json_schema,
                }
            ],
            "tool_choice": {"type": "tool", "name": "emit_structured_result"},
        }
        try:
            with httpx.Client(timeout=90.0) as client:
                resp = client.post(
                    f"{self.BASE_URL}/messages",
                    headers=self._headers(),
                    json=payload,
                )
                resp.raise_for_status()
                body = resp.json()
        except ProviderConfigError:
            raise
        except Exception as exc:
            raise ProviderExecutionError(f"Anthropic API error ({model}): {exc}") from exc

        for block in body.get("content") or []:
            if block.get("type") == "tool_use" and isinstance(block.get("input"), dict):
                return schema.model_validate(block["input"])
            if block.get("type") == "text" and block.get("text"):
                return schema.model_validate_json(extract_json_from_text(block["text"]))
        raise ProviderExecutionError("Anthropic returned no structured output.")


class OpenAIAPIAdapter(BaseAdapter):
    """OpenAI or OpenAI-compatible REST API adapter."""

    provider_id = "openai_api"

    def __init__(self, api_key: str = "", base_url: str = "https://api.openai.com/v1"):
        self.api_key = api_key.strip()
        self.base_url = (base_url or "https://api.openai.com/v1").rstrip("/")

    def _headers(self) -> dict[str, str]:
        if not self.api_key:
            raise ProviderConfigError(
                "OPENAI_API_KEY is not configured. Enter your key in AI Providers or .env."
            )
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    def fetch_live_models(self) -> list[ProviderModelOption]:
        if not self.api_key:
            return []
        try:
            with httpx.Client(timeout=8.0) as client:
                resp = client.get(f"{self.base_url}/models", headers=self._headers())
                resp.raise_for_status()
                data = resp.json().get("data") or []
            items: list[ProviderModelOption] = []
            for item in sorted(data, key=lambda x: str(x.get("id", ""))):
                mid = (item.get("id") or "").strip()
                if not mid:
                    continue
                if any(skip in mid.lower() for skip in ("embedding", "whisper", "tts", "dall-e", "moderation")):
                    continue
                items.append(
                    ProviderModelOption(
                        id=mid,
                        label=mid,
                        family="OpenAI Live",
                        tier="OpenAI API",
                        live_discovered=True,
                    )
                )
            return items
        except Exception:
            return []

    def test_connection(self, model: str) -> tuple[bool, float, str]:
        t0 = time.perf_counter()
        try:
            with httpx.Client(timeout=20.0) as client:
                resp = client.post(
                    f"{self.base_url}/chat/completions",
                    headers=self._headers(),
                    json={
                        "model": model,
                        "messages": [{"role": "user", "content": "Reply with OK."}],
                        "max_tokens": 16,
                    },
                )
                resp.raise_for_status()
            elapsed = round((time.perf_counter() - t0) * 1000.0, 1)
            return True, elapsed, f"Connected to {model} at {self.base_url}"
        except ProviderConfigError:
            raise
        except Exception as exc:
            raise ProviderExecutionError(f"OpenAI API test failed ({model}): {exc}") from exc

    def generate_structured(
        self,
        *,
        system_instruction: str,
        prompt: str,
        schema: type[T],
        model: str,
        temperature: float = 0.2,
    ) -> T:
        sys_msg = (
            f"{system_instruction}\n\n"
            f"Return ONLY valid JSON conforming to this JSON schema:\n{_schema_prompt_block(schema)}"
        )
        payload: dict[str, Any] = {
            "model": model,
            "messages": [
                {"role": "system", "content": sys_msg},
                {"role": "user", "content": prompt},
            ],
            "response_format": {"type": "json_object"},
        }
        # Reasoning models (o3/o4) reject temperature overrides
        if not model.startswith(("o1", "o3", "o4")):
            payload["temperature"] = temperature

        try:
            with httpx.Client(timeout=90.0) as client:
                resp = client.post(
                    f"{self.base_url}/chat/completions",
                    headers=self._headers(),
                    json=payload,
                )
                resp.raise_for_status()
                body = resp.json()
        except ProviderConfigError:
            raise
        except Exception as exc:
            raise ProviderExecutionError(f"OpenAI API error ({model}): {exc}") from exc

        choices = body.get("choices") or []
        content = ((choices[0].get("message") or {}).get("content") or "") if choices else ""
        return schema.model_validate_json(extract_json_from_text(content))


class OllamaAdapter(BaseAdapter):
    """Local Ollama REST service adapter."""

    provider_id = "ollama"

    def __init__(self, base_url: str = "http://localhost:11434"):
        self.base_url = (base_url or "http://localhost:11434").rstrip("/")

    def fetch_live_models(self) -> list[ProviderModelOption]:
        try:
            with httpx.Client(timeout=2.0) as client:
                resp = client.get(f"{self.base_url}/api/tags")
                resp.raise_for_status()
                models = resp.json().get("models") or []
            return [
                ProviderModelOption(
                    id=m["name"],
                    label=m["name"],
                    family="Ollama",
                    tier="Local",
                    live_discovered=True,
                )
                for m in models
                if m.get("name")
            ]
        except Exception:
            return []

    def test_connection(self, model: str) -> tuple[bool, float, str]:
        t0 = time.perf_counter()
        try:
            with httpx.Client(timeout=30.0) as client:
                resp = client.post(
                    f"{self.base_url}/api/chat",
                    json={
                        "model": model,
                        "messages": [{"role": "user", "content": "Reply with OK."}],
                        "stream": False,
                    },
                )
                resp.raise_for_status()
            elapsed = round((time.perf_counter() - t0) * 1000.0, 1)
            return True, elapsed, f"Ollama responded with {model}"
        except Exception as exc:
            raise ProviderExecutionError(f"Ollama error ({model}): {exc}") from exc

    def generate_structured(
        self,
        *,
        system_instruction: str,
        prompt: str,
        schema: type[T],
        model: str,
        temperature: float = 0.2,
    ) -> T:
        try:
            with httpx.Client(timeout=120.0) as client:
                resp = client.post(
                    f"{self.base_url}/api/chat",
                    json={
                        "model": model,
                        "messages": [
                            {"role": "system", "content": system_instruction},
                            {
                                "role": "user",
                                "content": f"{prompt}\n\nRespond strictly matching this JSON schema:\n{_schema_prompt_block(schema)}",
                            },
                        ],
                        "format": schema.model_json_schema(),
                        "options": {"temperature": temperature},
                        "stream": False,
                    },
                )
                resp.raise_for_status()
                body = resp.json()
        except Exception as exc:
            raise ProviderExecutionError(f"Ollama call failed ({model}): {exc}") from exc

        content = (body.get("message") or {}).get("content") or ""
        return schema.model_validate_json(extract_json_from_text(content))
