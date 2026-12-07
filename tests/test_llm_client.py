import httpx
import pytest

from leadflow.config import Settings
from leadflow.extractor import HeuristicExtractor, LLMExtractor
from leadflow.factory import build_extractor
from leadflow.llm import AnthropicClient, LLMError, LLMTimeout


class FakeResponse:
    def __init__(self, status_code, data):
        self.status_code = status_code
        self._data = data

    def json(self):
        return self._data


def test_anthropic_client_parses_text_and_usage(monkeypatch):
    captured = {}

    def fake_post(url, json, headers, timeout):
        captured.update(json=json, headers=headers)
        return FakeResponse(200, {
            "model": "m", "content": [{"type": "text", "text": "{}"}],
            "usage": {"input_tokens": 11, "output_tokens": 3},
        })

    monkeypatch.setattr(httpx, "post", fake_post)
    response = AnthropicClient("key", "m").complete("sys", [{"role": "user", "content": "x"}])

    assert response.text == "{}" and response.input_tokens == 11
    assert captured["json"]["temperature"] == 0
    assert captured["headers"]["x-api-key"] == "key"


def test_anthropic_client_maps_errors(monkeypatch):
    def timeout(*a, **k):
        raise httpx.ReadTimeout("slow")

    monkeypatch.setattr(httpx, "post", timeout)
    with pytest.raises(LLMTimeout):
        AnthropicClient("key", "m").complete("s", [])

    monkeypatch.setattr(httpx, "post", lambda *a, **k: FakeResponse(529, {}))
    with pytest.raises(LLMError):
        AnthropicClient("key", "m").complete("s", [])


def test_client_requires_key():
    with pytest.raises(ValueError):
        AnthropicClient("", "m")


def test_factory_uses_heuristic_without_key_and_llm_with_key():
    assert isinstance(build_extractor(Settings()), HeuristicExtractor)
    llm = build_extractor(Settings(anthropic_api_key="k"), prompt_version="v2")
    assert isinstance(llm, LLMExtractor) and llm.prompt_version == "v2"


def test_auth_errors_are_fatal(monkeypatch):
    from leadflow.llm import LLMFatalError

    body = {"error": {"type": "authentication_error", "message": "invalid x-api-key"}}
    monkeypatch.setattr(httpx, "post", lambda *a, **k: FakeResponse(401, body))
    with pytest.raises(LLMFatalError) as info:
        AnthropicClient("key", "m").complete("s", [])
    assert "authentication_error" in str(info.value)
