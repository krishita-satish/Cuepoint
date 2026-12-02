"""Provider-independent LLM abstraction with retries, timeouts, JSON validation & secret redaction.

Supported providers:
  - deterministic (zero-cost local evidence engine — default)
  - ollama (self-hosted local/private LLM via /api/chat)
  - openai (OpenAI chat completions JSON mode)
  - anthropic (Anthropic messages API)
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Any, Callable, Protocol

import httpx

from app.core.config import get_settings
from app.core.security import redact_secrets

RETRYABLE_STATUS_CODES = {408, 429, 500, 502, 503, 504}


class LLMProviderError(RuntimeError):
    """Sanitized provider error guaranteed free of raw API keys or credentials."""

    def __init__(self, message: str, *, status_code: int | None = None, retryable: bool = False) -> None:
        super().__init__(redact_secrets(message))
        self.status_code = status_code
        self.retryable = retryable


@dataclass(frozen=True)
class ProviderHealth:
    provider: str
    model: str
    status: str  # "CONFIGURED" | "DETERMINISTIC_LOCAL" | "NOT_CONFIGURED"
    external_llm_enabled: bool
    message: str


class LLMProvider(Protocol):
    provider_name: str
    model_name: str

    def generate_json(self, system_prompt: str, user_payload: str) -> dict[str, Any]: ...


def _parse_json_object(raw_text: str, provider_name: str) -> dict[str, Any]:
    text = (raw_text or "").strip()
    if not text:
        raise LLMProviderError(f"{provider_name} returned an empty response body.")
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start >= 0 and end > start:
            try:
                parsed = json.loads(text[start : end + 1])
            except json.JSONDecodeError as exc:
                raise LLMProviderError(
                    f"{provider_name} returned malformed JSON output: {exc.msg}"
                ) from exc
        else:
            raise LLMProviderError(f"{provider_name} did not return a JSON object.")
    if not isinstance(parsed, dict):
        raise LLMProviderError(
            f"{provider_name} returned JSON of type {type(parsed).__name__}; expected JSON object."
        )
    return parsed


def _post_with_retries(
    *,
    provider_name: str,
    url: str,
    headers: dict[str, str],
    payload: dict[str, Any],
    timeout: int,
    max_retries: int,
    http_client: httpx.Client | None = None,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> httpx.Response:
    close_after = http_client is None
    client = http_client or httpx.Client(timeout=timeout)
    last_exc: Exception | None = None
    try:
        for attempt in range(max_retries + 1):
            try:
                resp = client.post(url, headers=headers, json=payload)
                if resp.status_code in RETRYABLE_STATUS_CODES:
                    if attempt < max_retries:
                        sleep_fn(min(0.5 * (2**attempt), 4.0))
                        continue
                    raise LLMProviderError(
                        f"{provider_name} request failed after {attempt + 1} attempts (HTTP {resp.status_code}): {resp.text[:240]}",
                        status_code=resp.status_code,
                        retryable=True,
                    )
                if resp.status_code >= 400:
                    raise LLMProviderError(
                        f"{provider_name} rejected request (HTTP {resp.status_code}): {resp.text[:240]}",
                        status_code=resp.status_code,
                        retryable=False,
                    )
                return resp
            except LLMProviderError:
                raise
            except (httpx.TimeoutException, httpx.ConnectError, httpx.NetworkError) as exc:
                last_exc = exc
                if attempt < max_retries:
                    sleep_fn(min(0.5 * (2**attempt), 4.0))
                    continue
                raise LLMProviderError(
                    f"{provider_name} transport error after {attempt + 1} attempts: {exc}",
                    retryable=True,
                ) from exc
            except Exception as exc:
                raise LLMProviderError(f"{provider_name} unexpected error: {exc}") from exc
        raise LLMProviderError(f"{provider_name} failed: {last_exc}")
    finally:
        if close_after:
            client.close()


class OpenAIJSONProvider:
    provider_name = "openai"

    def __init__(
        self,
        api_key: str,
        model_name: str = "gpt-4o-mini",
        timeout: int = 25,
        max_retries: int = 2,
        http_client: httpx.Client | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self.api_key = api_key
        self.model_name = model_name
        self.timeout = timeout
        self.max_retries = max_retries
        self._client = http_client
        self._sleep = sleep_fn

    def generate_json(self, system_prompt: str, user_payload: str) -> dict[str, Any]:
        if not self.api_key:
            raise LLMProviderError("OPENAI_API_KEY is not configured.")
        resp = _post_with_retries(
            provider_name=self.provider_name,
            url="https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}"},
            payload={
                "model": self.model_name,
                "response_format": {"type": "json_object"},
                "temperature": 0.1,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_payload},
                ],
            },
            timeout=self.timeout,
            max_retries=self.max_retries,
            http_client=self._client,
            sleep_fn=self._sleep,
        )
        try:
            body = resp.json()
            content = body["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise LLMProviderError(f"OpenAI response payload missing expected message content: {exc}") from exc
        return _parse_json_object(content, self.provider_name)


class AnthropicJSONProvider:
    provider_name = "anthropic"

    def __init__(
        self,
        api_key: str,
        model_name: str = "claude-3-5-haiku-latest",
        timeout: int = 25,
        max_retries: int = 2,
        http_client: httpx.Client | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self.api_key = api_key
        self.model_name = model_name
        self.timeout = timeout
        self.max_retries = max_retries
        self._client = http_client
        self._sleep = sleep_fn

    def generate_json(self, system_prompt: str, user_payload: str) -> dict[str, Any]:
        if not self.api_key:
            raise LLMProviderError("ANTHROPIC_API_KEY is not configured.")
        resp = _post_with_retries(
            provider_name=self.provider_name,
            url="https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": self.api_key,
                "anthropic-version": "2023-06-01",
            },
            payload={
                "model": self.model_name,
                "max_tokens": 1200,
                "temperature": 0.1,
                "system": system_prompt + "\nReturn strictly valid JSON.",
                "messages": [{"role": "user", "content": user_payload}],
            },
            timeout=self.timeout,
            max_retries=self.max_retries,
            http_client=self._client,
            sleep_fn=self._sleep,
        )
        try:
            body = resp.json()
            text = body["content"][0]["text"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise LLMProviderError(f"Anthropic response payload missing expected text content: {exc}") from exc
        return _parse_json_object(text, self.provider_name)


class OllamaJSONProvider:
    """Self-hosted / local Ollama JSON chat provider (zero external API fees)."""

    provider_name = "ollama"

    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        model_name: str = "llama3.1",
        timeout: int = 45,
        max_retries: int = 2,
        http_client: httpx.Client | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model_name = model_name
        self.timeout = timeout
        self.max_retries = max_retries
        self._client = http_client
        self._sleep = sleep_fn

    def generate_json(self, system_prompt: str, user_payload: str) -> dict[str, Any]:
        if not self.base_url:
            raise LLMProviderError("OLLAMA_BASE_URL is not configured.")
        resp = _post_with_retries(
            provider_name=self.provider_name,
            url=f"{self.base_url}/api/chat",
            headers={"Content-Type": "application/json"},
            payload={
                "model": self.model_name,
                "format": "json",
                "stream": False,
                "options": {"temperature": 0.1},
                "messages": [
                    {"role": "system", "content": system_prompt + "\nReturn strictly valid JSON."},
                    {"role": "user", "content": user_payload},
                ],
            },
            timeout=self.timeout,
            max_retries=self.max_retries,
            http_client=self._client,
            sleep_fn=self._sleep,
        )
        try:
            body = resp.json()
            content = body["message"]["content"]
        except (ValueError, KeyError, TypeError) as exc:
            raise LLMProviderError(f"Ollama response payload missing expected message content: {exc}") from exc
        return _parse_json_object(content, self.provider_name)


def get_llm_provider_health() -> ProviderHealth:
    s = get_settings()
    if s.ai_provider == "openai":
        if s.openai_api_key:
            return ProviderHealth("openai", s.ai_chat_model, "CONFIGURED", True, "OpenAI provider configured.")
        return ProviderHealth(
            "openai",
            s.ai_chat_model,
            "NOT_CONFIGURED",
            False,
            "OPENAI_API_KEY missing; deterministic local engine active.",
        )
    if s.ai_provider == "anthropic":
        if s.anthropic_api_key:
            return ProviderHealth("anthropic", s.ai_chat_model, "CONFIGURED", True, "Anthropic provider configured.")
        return ProviderHealth(
            "anthropic",
            s.ai_chat_model,
            "NOT_CONFIGURED",
            False,
            "ANTHROPIC_API_KEY missing; deterministic local engine active.",
        )
    if s.ai_provider == "ollama":
        if s.ollama_base_url:
            return ProviderHealth(
                "ollama",
                s.ai_chat_model,
                "CONFIGURED",
                True,
                f"Ollama self-hosted provider configured ({s.ollama_base_url}).",
            )
        return ProviderHealth(
            "ollama",
            s.ai_chat_model,
            "NOT_CONFIGURED",
            False,
            "OLLAMA_BASE_URL missing; deterministic local engine active.",
        )
    return ProviderHealth(
        "deterministic",
        "cuepoint-rule-engine-v3.1",
        "DETERMINISTIC_LOCAL",
        False,
        "Running zero-cost deterministic evidence engine. Configure AI_PROVIDER (openai | anthropic | ollama) for optional LLM synthesis.",
    )


def get_optional_llm_provider() -> LLMProvider | None:
    s = get_settings()
    if s.ai_provider == "openai" and s.openai_api_key:
        return OpenAIJSONProvider(
            s.openai_api_key,
            s.ai_chat_model,
            timeout=s.ai_request_timeout_seconds,
            max_retries=s.ai_max_retries,
        )
    if s.ai_provider == "anthropic" and s.anthropic_api_key:
        return AnthropicJSONProvider(
            s.anthropic_api_key,
            s.ai_chat_model,
            timeout=s.ai_request_timeout_seconds,
            max_retries=s.ai_max_retries,
        )
    if s.ai_provider == "ollama" and s.ollama_base_url:
        return OllamaJSONProvider(
            s.ollama_base_url,
            s.ai_chat_model,
            timeout=max(s.ai_request_timeout_seconds, 30),
            max_retries=s.ai_max_retries,
        )
    return None
