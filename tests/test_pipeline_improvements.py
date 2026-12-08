"""Company persistence, extraction reuse and activity-log ordering."""
import pytest

from leadflow import samples
from leadflow.config import Settings
from leadflow.delivery import SimulatedDeliverer
from leadflow.extractor import ExtractionError
from leadflow.models import Extraction, ExtractionResult, ServiceCategory
from leadflow.pipeline import Pipeline
from leadflow.repository import Repository
from tests.fakes import NoSleep

HOT_TEXT = "I'm the founder of Bloom Cafe. Need an ecommerce website, budget 3 lakh, launch ASAP"
VAGUE_TEXT = "Interested in a website for my shop"


class CountingExtractor:
    name = "counting:v1"

    def __init__(self, company=None, fail=False):
        self.calls = 0
        self.company = company
        self.fail = fail

    def extract(self, text):
        self.calls += 1
        if self.fail:
            raise ExtractionError("boom", attempts=1)
        ex = Extraction(need="website", service_category=ServiceCategory.WEBSITE, budget_inr=300000,
                        timeline_days=10, is_decision_maker=True, company=self.company)
        return ExtractionResult(extraction=ex, extractor=self.name, model="m", prompt_version="p",
                                input_tokens=100, output_tokens=40)


class VagueExtractor(CountingExtractor):
    def extract(self, text):
        self.calls += 1
        ex = Extraction(need="website", service_category=ServiceCategory.WEBSITE)
        return ExtractionResult(extraction=ex, extractor=self.name, input_tokens=100, output_tokens=40)


def make(extractor, tmp_path=None):
    repo = Repository(":memory:" if tmp_path is None else str(tmp_path / "t.db"))
    return Pipeline(repo, Settings(), extractor=extractor, deliverer=SimulatedDeliverer(), sleeper=NoSleep()), repo


def web(sid, text, email="neha@bloom.in", **kw):
    return samples.web_form(sid, text, name="Neha Rao", email=email, **kw)


def test_company_found_by_the_extractor_is_stored_on_the_lead():
    pipe, repo = make(CountingExtractor(company="Bloom Cafe"))

    [result] = pipe.process("website", web("c1", HOT_TEXT))

    assert repo.get_lead(result.lead_id).company == "Bloom Cafe"


def test_company_typed_into_the_form_is_not_overwritten_by_the_model():
    pipe, repo = make(CountingExtractor(company="Model Guess Ltd"))

    [result] = pipe.process("website", web("c2", HOT_TEXT, company="Bloom Cafe"))

    assert repo.get_lead(result.lead_id).company == "Bloom Cafe"


def test_missing_company_stays_empty():
    pipe, repo = make(CountingExtractor(company=None))

    [result] = pipe.process("website", web("c3", HOT_TEXT))

    assert repo.get_lead(result.lead_id).company is None


def test_finalizing_an_unanswered_lead_reuses_the_extraction_instead_of_paying_again():
    extractor = VagueExtractor()
    pipe, repo = make(extractor)
    [first] = pipe.process("website", web("f1", VAGUE_TEXT))
    assert first.route == "clarify" and extractor.calls == 1

    [final] = pipe.finalize_unanswered()

    assert extractor.calls == 1
    assert final.extraction == first.extraction
    assert final.input_tokens == 0


def test_identical_text_is_extracted_once_even_across_different_leads():
    extractor = CountingExtractor()
    pipe, _ = make(extractor)

    pipe.process("website", web("d1", HOT_TEXT, email="a@x.io"))
    pipe.process("website", web("d2", HOT_TEXT, email="b@y.io"))

    assert extractor.calls == 1


def test_a_different_text_is_extracted_again():
    extractor = CountingExtractor()
    pipe, _ = make(extractor)

    pipe.process("website", web("e1", HOT_TEXT, email="a@x.io"))
    pipe.process("website", web("e2", HOT_TEXT + " also need seo", email="b@y.io"))

    assert extractor.calls == 2


def test_failed_extractions_are_never_cached():
    extractor = CountingExtractor(fail=True)
    pipe, repo = make(extractor)

    pipe.process("website", web("g1", HOT_TEXT, email="a@x.io"))
    pipe.process("website", web("g2", HOT_TEXT, email="b@y.io"))

    assert extractor.calls == 2
    assert len(repo.errors()) == 2


def test_cache_survives_a_restart(tmp_path):
    first = CountingExtractor()
    pipe, repo = make(first, tmp_path)
    pipe.process("website", web("r1", HOT_TEXT))

    second = CountingExtractor()
    pipe2, _ = make(second, tmp_path)
    pipe2.process("website", web("r2", HOT_TEXT, email="other@z.io"))

    assert first.calls == 1 and second.calls == 0


def test_status_becomes_scored_before_the_message_is_logged_as_sent():
    pipe, repo = make(CountingExtractor())

    [result] = pipe.process("website", web("o1", HOT_TEXT))

    acts = repo.activities(result.lead_id)
    changes = [a["detail"]["to"] for a in acts if a["kind"] == "status_changed"]
    kinds = [a["kind"] for a in acts]
    scored_at = next(i for i, a in enumerate(acts) if a["kind"] == "status_changed" and a["detail"]["to"] == "scored")
    assert scored_at < kinds.index("message_sent")
    assert changes[-1] == "follow_up_sent"


def test_cache_key_distinguishes_extractors():
    shared = Repository(":memory:")
    a = Pipeline(shared, Settings(), extractor=CountingExtractor(), deliverer=SimulatedDeliverer(), sleeper=NoSleep())
    other = CountingExtractor()
    other.name = "counting:v2"
    b = Pipeline(shared, Settings(), extractor=other, deliverer=SimulatedDeliverer(), sleeper=NoSleep())

    a.process("website", web("k1", HOT_TEXT, email="a@x.io"))
    b.process("website", web("k2", HOT_TEXT, email="b@y.io"))

    assert other.calls == 1


class FallbackExtractor(CountingExtractor):
    def extract(self, text):
        result = super().extract(text)
        return result.model_copy(update={"used_fallback": True})


def test_fallback_results_are_not_cached_so_recovery_of_the_primary_takes_effect():
    extractor = FallbackExtractor()
    pipe, _ = make(extractor)

    pipe.process("website", web("f1", HOT_TEXT, email="a@x.io"))
    pipe.process("website", web("f2", HOT_TEXT, email="b@y.io"))

    assert extractor.calls == 2
