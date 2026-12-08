import json
import logging

from leadflow import samples
from leadflow.config import Settings
from leadflow.delivery import SimulatedDeliverer
from leadflow.extractor import HeuristicExtractor
from leadflow.pipeline import Pipeline
from leadflow.repository import Repository
from leadflow.tracing import JsonFormatter, configure_logging
from tests.fakes import NoSleep

HOT_TEXT = "I'm the founder of Bloom Cafe. Need an ecommerce website, budget 3 lakh, launch ASAP"


def record(msg, **extra):
    rec = logging.LogRecord("leadflow.trace", logging.INFO, __file__, 1, msg, None, None)
    for key, value in extra.items():
        setattr(rec, key, value)
    return rec


def test_json_formatter_emits_one_json_object_with_structured_fields():
    line = JsonFormatter().format(record("lead_processed", trace={"lead_id": "L1", "route": "book_meeting"}))

    data = json.loads(line)
    assert data["event"] == "lead_processed" and data["level"] == "INFO"
    assert data["lead_id"] == "L1" and data["route"] == "book_meeting" and "ts" in data


def test_json_formatter_masks_pii_in_free_text():
    line = JsonFormatter().format(record("failed for neha@bloom.in", trace={}))

    assert "neha@bloom.in" not in line


def test_pipeline_logs_a_trace_line_without_pii(caplog):
    repo = Repository(":memory:")
    pipe = Pipeline(repo, Settings(), extractor=HeuristicExtractor(), deliverer=SimulatedDeliverer(), sleeper=NoSleep())

    with caplog.at_level(logging.INFO, logger="leadflow.trace"):
        pipe.process("website", samples.web_form("t1", HOT_TEXT, name="Neha Rao", email="neha@bloom.in"))

    [rec] = [r for r in caplog.records if r.name == "leadflow.trace"]
    trace = rec.trace
    assert trace["route"] == "book_meeting" and trace["latency_ms"] >= 0
    assert "neha@bloom.in" not in json.dumps(trace) and "Neha" not in json.dumps(trace)


def test_configure_logging_is_idempotent_and_honours_the_json_flag():
    root = logging.getLogger("leadflow")
    saved = list(root.handlers)
    for handler in saved:
        root.removeHandler(handler)
    try:
        configure_logging(json_logs=True)
        configure_logging(json_logs=True)
        assert len(root.handlers) == 1
        assert isinstance(root.handlers[0].formatter, JsonFormatter)
    finally:
        for handler in list(root.handlers):
            root.removeHandler(handler)
        for handler in saved:
            root.addHandler(handler)
