"""Jev (TypeSafe System One) extractor: mapping, uncertainty handling, failures, pipeline fit."""
import httpx
import pytest

from leadflow import samples
from leadflow.config import Settings
from leadflow.extractor import ExtractionError
from leadflow.factory import build_extractor
from leadflow.jev import QUESTIONS, JevClient, JevExtractor
from leadflow.llm import LLMError, LLMFatalError
from leadflow.models import Intent, ServiceCategory
from leadflow.pipeline import Pipeline
from leadflow.repository import Repository
from tests.fakes import NoSleep


def choice(option, confidence=0.95):
    return {"type": "choice", "choice": option, "confidence": confidence, "probabilities": {option: confidence}}


def jev_response(**overrides):
    answers = {
        "service_category": choice("website"),
        "intent": choice("purchase"),
        "budget": choice("high"),
        "timeline": choice("within_30_days"),
        "decision_maker": choice("yes"),
        "hinglish": {"type": "noul", "noul": 0.1},
    }
    answers.update(overrides)
    return {"model": "jev-1.14.0", "answers": answers, "usage": {"input_tokens": 900, "output_tokens": 60}}


class FakeJev:
    model = "jev-latest"

    def __init__(self, script):
        self.script = list(script)
        self.calls = []

    def ask(self, state, questions):
        self.calls.append((state, questions))
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def extractor(*script, **kwargs):
    return JevExtractor(FakeJev(script), sleeper=NoSleep(), **kwargs)


def test_typed_answers_map_onto_the_extraction_schema():
    result = extractor(jev_response()).extract("founder, website, 2 lakh, ASAP")

    ex = result.extraction
    assert ex.service_category == ServiceCategory.WEBSITE and ex.intent == Intent.PURCHASE
    assert (ex.budget_inr, ex.timeline_days, ex.is_decision_maker) == (150000, 14, True)
    assert result.extractor == "jev:jq2" and result.model == "jev-1.14.0"
    assert (result.input_tokens, result.output_tokens) == (900, 60)


def test_low_confidence_answers_become_unknown_and_are_reported():
    response = jev_response(budget=choice("high", 0.3), decision_maker=choice("yes", 0.4))

    result = extractor(response).extract("maybe a website")

    assert result.extraction.budget_inr is None
    assert result.extraction.is_decision_maker is None
    assert set(result.dropped_fields) == {"budget", "decision_maker"}


def test_no_rush_and_not_stated_map_to_rubric_tiers():
    response = jev_response(timeline=choice("no_rush"), budget=choice("not_stated"),
                            hinglish={"type": "noul", "noul": 0.9})
    ex = extractor(response).extract("x").extraction
    assert ex.timeline_days == 365 and ex.budget_inr is None and ex.language == "hinglish"


def test_one_request_asks_every_question():
    fake = FakeJev([jev_response()])
    JevExtractor(fake, sleeper=NoSleep()).extract("hello")
    assert set(fake.calls[0][1]) == set(QUESTIONS)


def test_transient_errors_are_retried_and_fatal_errors_are_not():
    assert extractor(LLMError("503"), jev_response()).extract("x").attempts == 2
    with pytest.raises(ExtractionError) as info:
        extractor(LLMFatalError("401")).extract("x")
    assert info.value.attempts == 1
    with pytest.raises(ExtractionError):
        extractor(LLMError("a"), LLMError("b"), LLMError("c")).extract("x")


def test_unknown_option_is_an_extraction_error_not_a_crash():
    with pytest.raises(ExtractionError):
        extractor(jev_response(intent=choice("buying_spaceship"))).extract("x")


def test_jev_client_posts_systemone_request(monkeypatch):
    captured = {}

    class Response:
        status_code = 200

        def json(self):
            return jev_response()

    def fake_post(url, json, headers, timeout):
        captured.update(url=url, json=json, headers=headers)
        return Response()

    monkeypatch.setattr(httpx, "post", fake_post)
    JevClient("ts-key").ask("state text", QUESTIONS)

    assert captured["url"] == "https://api.typesafe.ai/v1/systemone"
    assert captured["json"]["model"] == "jev-latest" and captured["json"]["state"] == "state text"
    assert captured["headers"]["authorization"] == "Bearer ts-key"
    with pytest.raises(ValueError):
        JevClient("")


def test_factory_builds_jev_only_when_explicitly_selected():
    jev = build_extractor(Settings(llm_provider="typesafe", typesafe_api_key="k", primary_model="jev-latest"))
    assert isinstance(jev, JevExtractor)


def test_pipeline_runs_unchanged_with_jev_and_degrades_when_it_fails():
    pipe = Pipeline(Repository(":memory:"), Settings(), extractor=extractor(jev_response()), sleeper=NoSleep())
    [hot] = pipe.process("website", samples.web_form("j1", "Founder, website, 2 lakh, ASAP", name="A", email="a@x.io"))
    assert (hot.band, hot.route, hot.extractor) == ("hot", "book_meeting", "jev:jq2")

    failing = Pipeline(Repository(":memory:"), Settings(), extractor=extractor(LLMFatalError("401")), sleeper=NoSleep())
    [degraded] = failing.process("website", samples.web_form("j2", "Founder, website, 2 lakh, ASAP", name="A", email="a@x.io"))
    assert degraded.extractor == "heuristic:degraded"
    assert failing.repo.errors()[0]["stage"] == "extraction"


def test_jq2_questions_share_no_example_phrases_with_the_eval_dataset():
    """Guard against test-set leakage (jq1 reused dataset phrases; see FAILURE_ANALYSIS)."""
    import json
    import re
    from pathlib import Path

    from leadflow.jev import QUESTIONS_JQ2

    dataset = json.loads((Path(__file__).resolve().parent.parent / "eval" / "dataset.json").read_text(encoding="utf-8"))
    corpus = " ".join(json.dumps(c.get("spec", {}), ensure_ascii=False).lower() for c in dataset["cases"])
    quoted = re.findall(r"'([^']{4,})'", json.dumps(QUESTIONS_JQ2, ensure_ascii=False))
    leaked = [q for q in quoted if q.lower() in corpus]
    assert leaked == []


def test_unknown_question_set_rejected():
    with pytest.raises(ValueError):
        JevExtractor(FakeJev([]), question_set="nope")


def test_jev_is_the_default_provider_with_openai_fallback(monkeypatch, tmp_path):
    from leadflow.extractor import ChainExtractor, LLMExtractor

    monkeypatch.setenv("JEV_API_KEY", "ts-key")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-key")
    settings = Settings.from_env(env_file=tmp_path / "none.env")
    extractor_ = build_extractor(settings)

    assert settings.llm_provider == "typesafe" and settings.primary_model == "jev-latest"
    assert isinstance(extractor_, ChainExtractor)
    assert isinstance(extractor_._extractors[0], JevExtractor)
    assert isinstance(extractor_._extractors[1], LLMExtractor)


def test_chain_falls_back_to_second_extractor_and_marks_it():
    from leadflow.extractor import ChainExtractor, HeuristicExtractor

    chain = ChainExtractor([extractor(LLMFatalError("401")), HeuristicExtractor()])
    result = chain.extract("founder, website, 2 lakh, ASAP")

    assert result.used_fallback and result.extractor == "heuristic:v1"
    with pytest.raises(ExtractionError):
        ChainExtractor([extractor(LLMFatalError("401"))]).extract("x")
