import httpx
import pytest

from leadflow.config import Settings
from leadflow.extractor import HeuristicExtractor, LLMExtractor
from leadflow.factory import build_extractor
from leadflow.config import load_env_file, resolve_provider
from leadflow.llm import AnthropicClient, LLMError, LLMTimeout, OpenAIClient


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
    llm = build_extractor(Settings(llm_provider="anthropic", anthropic_api_key="k"), prompt_version="v2")
    assert isinstance(llm, LLMExtractor) and llm.prompt_version == "v2"


def test_factory_builds_openai_primary_and_fallback():
    settings = Settings(llm_provider="openai", openai_api_key="k", primary_model="gpt-4o-mini",
                        fallback_model="gpt-4o")
    extractor = build_extractor(settings)
    assert [type(c) for c in extractor._clients] == [OpenAIClient, OpenAIClient]
    assert [c.model for c in extractor._clients] == ["gpt-4o-mini", "gpt-4o"]


def test_openai_client_sends_json_mode_and_parses_usage(monkeypatch):
    captured = {}

    def fake_post(url, json, headers, timeout):
        captured.update(url=url, json=json, headers=headers)
        return FakeResponse(200, {
            "model": "gpt-4o-mini",
            "choices": [{"message": {"role": "assistant", "content": "{\"a\": 1}"}}],
            "usage": {"prompt_tokens": 20, "completion_tokens": 4},
        })

    monkeypatch.setattr(httpx, "post", fake_post)
    response = OpenAIClient("sk-test", "gpt-4o-mini").complete("sys", [{"role": "user", "content": "x"}])

    assert response.text == '{"a": 1}'
    assert (response.input_tokens, response.output_tokens) == (20, 4)
    assert captured["json"]["messages"][0] == {"role": "system", "content": "sys"}
    assert captured["json"]["response_format"] == {"type": "json_object"}
    assert captured["json"]["temperature"] == 0
    assert captured["headers"]["authorization"] == "Bearer sk-test"


def test_openai_reasoning_models_omit_temperature(monkeypatch):
    captured = {}

    def fake_post(url, json, headers, timeout):
        captured.update(json=json)
        return FakeResponse(200, {"choices": [{"message": {"content": "{}"}}]})

    monkeypatch.setattr(httpx, "post", fake_post)
    OpenAIClient("k", "gpt-5-mini").complete("s", [])
    assert "temperature" not in captured["json"]


def test_openai_errors_map_to_fatal_and_retryable(monkeypatch):
    from leadflow.llm import LLMFatalError

    bad_key = {"error": {"message": "Incorrect API key provided", "code": "invalid_api_key"}}
    monkeypatch.setattr(httpx, "post", lambda *a, **k: FakeResponse(401, bad_key))
    with pytest.raises(LLMFatalError) as info:
        OpenAIClient("k", "gpt-4o-mini").complete("s", [])
    assert "invalid_api_key" in str(info.value)

    monkeypatch.setattr(httpx, "post", lambda *a, **k: FakeResponse(429, {"error": {"code": "rate_limit"}}))
    with pytest.raises(LLMError) as info:
        OpenAIClient("k", "gpt-4o-mini").complete("s", [])
    assert not isinstance(info.value, LLMFatalError)
    with pytest.raises(ValueError):
        OpenAIClient("", "m")


def test_provider_resolution():
    assert resolve_provider("auto", "o", "a") == "openai"
    assert resolve_provider("auto", None, "a") == "anthropic"
    assert resolve_provider("auto", None, None) is None
    assert resolve_provider("anthropic", "o", None) == "anthropic"


def test_env_file_loader_never_overrides_real_env(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    lines = ["# comment", "LEADFLOW_X_TEST='from-file'", "OPENAI_API_KEY=file-key", "not a pair"]
    env.write_text("\n".join(lines) + "\n", encoding="utf-8")
    monkeypatch.delenv("LEADFLOW_X_TEST", raising=False)

    load_env_file(env)

    import os
    assert os.environ["LEADFLOW_X_TEST"] == "from-file"
    assert os.environ["OPENAI_API_KEY"] == ""  # blanked by conftest, file must not win
    monkeypatch.delenv("LEADFLOW_X_TEST")


def test_settings_from_env_picks_openai_defaults(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-x")
    monkeypatch.delenv("LEADFLOW_PRIMARY_MODEL", raising=False)
    settings = Settings.from_env(env_file=tmp_path / "missing.env")
    assert settings.llm_provider == "openai"
    assert settings.api_key == "sk-x"
    assert (settings.primary_model, settings.fallback_model) == ("gpt-4o-mini", "gpt-4o")


def test_auth_errors_are_fatal(monkeypatch):
    from leadflow.llm import LLMFatalError

    body = {"error": {"type": "authentication_error", "message": "invalid x-api-key"}}
    monkeypatch.setattr(httpx, "post", lambda *a, **k: FakeResponse(401, body))
    with pytest.raises(LLMFatalError) as info:
        AnthropicClient("key", "m").complete("s", [])
    assert "authentication_error" in str(info.value)


def test_env_loader_strips_inline_comments_so_template_comments_never_become_secrets(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text('SECRET_A=   # public hint\nSECRET_B=abc  # trailing\nSECRET_C="has # inside"\n', encoding="utf-8")
    for key in ("SECRET_A", "SECRET_B", "SECRET_C"):
        monkeypatch.delenv(key, raising=False)

    load_env_file(env)

    import os
    assert os.environ["SECRET_A"] == "" and os.environ["SECRET_B"] == "abc"
    assert os.environ["SECRET_C"] == "has # inside"
    for key in ("SECRET_A", "SECRET_B", "SECRET_C"):
        monkeypatch.delenv(key, raising=False)
