import pytest

from eval import run as eval_run
from eval.faults import OutageExtractor
from leadflow.config import Settings
from leadflow.extractor import ChainExtractor, ExtractionError, HeuristicExtractor

CASES = [
    {"id": "A", "category": "hot", "split": "dev",
     "spec": {"channel": "web_form", "submission_id": "fa", "name": "A B", "email": "a@x.io",
              "message": "I'm the founder of Bloom Cafe. Need an ecommerce website, budget 3 lakh, launch ASAP"},
     "labels": {"band": "hot", "routes": ["book_meeting", "human_review"]}},
]


def test_outage_extractor_always_raises_extraction_error():
    with pytest.raises(ExtractionError):
        OutageExtractor("jev").extract("anything")


def test_chain_of_two_outages_raises_so_pipeline_can_degrade():
    chain = ChainExtractor([OutageExtractor("jev"), OutageExtractor("openai")])
    with pytest.raises(ExtractionError):
        chain.extract("x")


def test_chain_prefers_the_backup_when_the_primary_is_down():
    chain = ChainExtractor([OutageExtractor("jev"), HeuristicExtractor()])
    result = chain.extract("Need a website, budget 3 lakh")
    assert result.used_fallback is True


def test_all_down_variant_needs_no_api_key_and_every_lead_is_degraded():
    variant = eval_run.VARIANTS["fallback-all-down"]
    assert not eval_run.needs_key(variant)
    records = eval_run.run_once(CASES, eval_run.make_extractor(variant, Settings()), Settings())
    assert records[0]["result"]["extractor"] == "heuristic:degraded"
    assert records[0]["result"]["route"] in ("book_meeting", "human_review")


def test_jev_down_variant_needs_the_backup_key():
    assert eval_run.needs_key(eval_run.VARIANTS["fallback-jev-down"])
    assert "fallback-jev-down" not in eval_run.available_variants(Settings())
