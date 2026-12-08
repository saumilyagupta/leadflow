"""Minimal LLM client abstraction.

The pipeline depends on the LLMClient protocol only, so tests inject a scripted fake and
the eval harness can swap models. The Anthropic client talks to the Messages API over
httpx directly to keep dependencies small.
"""
from dataclasses import dataclass
from typing import Dict, List

import httpx


class LLMError(Exception):
    """Any failure to get a usable completion from the provider."""


class LLMTimeout(LLMError):
    pass


class LLMFatalError(LLMError):
    """Request can never succeed as sent (bad key, bad model, bad request): do not retry."""


FATAL_STATUS = frozenset({400, 401, 403, 404})


@dataclass(frozen=True)
class LLMResponse:
    text: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0


class LLMClient:
    """Protocol: complete(system, messages) -> LLMResponse."""

    model: str = "unknown"

    def complete(self, system: str, messages: List[Dict[str, str]]) -> LLMResponse:
        raise NotImplementedError


def _post_json(provider: str, url: str, body: dict, headers: dict, timeout: float) -> dict:
    """POST and map transport/HTTP failures onto the LLMError hierarchy."""
    try:
        response = httpx.post(url, json=body, headers=headers, timeout=timeout)
    except httpx.TimeoutException as exc:
        raise LLMTimeout(provider + " request timed out") from exc
    except httpx.HTTPError as exc:
        raise LLMError(provider + " transport error: " + type(exc).__name__) from exc
    if response.status_code != 200:
        try:
            error = response.json().get("error") or {}
        except ValueError:
            error = {}
        if not isinstance(error, dict):
            error = {"message": str(error)}
        error_cls = LLMFatalError if response.status_code in FATAL_STATUS else LLMError
        raise error_cls("{} HTTP {} {}: {}".format(
            provider, response.status_code, error.get("type") or error.get("code") or "",
            str(error.get("message", ""))[:200]))
    return response.json()


class AnthropicClient(LLMClient):
    URL = "https://api.anthropic.com/v1/messages"
    API_VERSION = "2023-06-01"

    def __init__(self, api_key: str, model: str, timeout_s: float = 20.0, max_tokens: int = 800):
        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY is required for AnthropicClient")
        self._api_key = api_key
        self.model = model
        self._timeout = timeout_s
        self._max_tokens = max_tokens

    def complete(self, system: str, messages: List[Dict[str, str]]) -> LLMResponse:
        body = {
            "model": self.model,
            "max_tokens": self._max_tokens,
            "temperature": 0,
            "system": system,
            "messages": messages,
        }
        headers = {
            "x-api-key": self._api_key,
            "anthropic-version": self.API_VERSION,
            "content-type": "application/json",
        }
        data = _post_json("anthropic", self.URL, body, headers, self._timeout)
        text = "".join(
            block.get("text", "") for block in data.get("content", []) if block.get("type") == "text"
        )
        usage = data.get("usage") or {}
        return LLMResponse(
            text=text,
            model=data.get("model", self.model),
            input_tokens=int(usage.get("input_tokens", 0)),
            output_tokens=int(usage.get("output_tokens", 0)),
        )


# Reasoning-model families reject a custom temperature; everything else runs at 0.
_NO_TEMPERATURE_PREFIXES = ("o1", "o3", "o4", "gpt-5")


class OpenAIClient(LLMClient):
    URL = "https://api.openai.com/v1/chat/completions"

    def __init__(self, api_key: str, model: str, timeout_s: float = 20.0, max_tokens: int = 800,
                 base_url: str = URL):
        if not api_key:
            raise ValueError("OPENAI_API_KEY is required for OpenAIClient")
        self._api_key = api_key
        self.model = model
        self._timeout = timeout_s
        self._max_tokens = max_tokens
        self._url = base_url

    def complete(self, system: str, messages: List[Dict[str, str]]) -> LLMResponse:
        body = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}] + list(messages),
            "max_completion_tokens": self._max_tokens,
            # JSON mode guarantees syntactically valid JSON; the schema is still enforced by Pydantic.
            "response_format": {"type": "json_object"},
        }
        if not self.model.startswith(_NO_TEMPERATURE_PREFIXES):
            body["temperature"] = 0
        headers = {"authorization": "Bearer " + self._api_key, "content-type": "application/json"}
        data = _post_json("openai", self._url, body, headers, self._timeout)
        choices = data.get("choices") or [{}]
        text = (choices[0].get("message") or {}).get("content") or ""
        usage = data.get("usage") or {}
        return LLMResponse(
            text=text,
            model=data.get("model", self.model),
            input_tokens=int(usage.get("prompt_tokens", 0)),
            output_tokens=int(usage.get("completion_tokens", 0)),
        )
