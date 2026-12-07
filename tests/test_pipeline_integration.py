"""Layer 3: full pipeline against a real SQLite DB with deterministic extractors."""
import sqlite3
import threading

import pytest

from leadflow import samples
from leadflow.config import Settings
from leadflow.delivery import DeliveryError, SimulatedDeliverer, retry_failed
from leadflow.extractor import LLMExtractor
from leadflow.llm import LLMTimeout
from leadflow.models import LeadStatus
from leadflow.pipeline import Pipeline
from leadflow.repository import Repository
from tests.fakes import FakeLLM, NoSleep

HOT_TEXT = "I'm the founder of Bloom Cafe. Need an ecommerce website, budget 3 lakh, launch ASAP"
WARM_TEXT = "Interested in a mobile app for a clinic, will decide budget later, maybe in 4 months"


@pytest.fixture
def repo():
    return Repository(":memory:")


@pytest.fixture
def deliverer():
    return SimulatedDeliverer()


@pytest.fixture
def pipe(repo, deliverer):
    return Pipeline(repo, Settings(), deliverer=deliverer, sleeper=NoSleep())


def web(sid, text, email="neha@bloom.in", **kw):
    return samples.web_form(sid, text, name="Neha Rao", email=email, **kw)


def test_hot_lead_end_to_end_books_meeting_and_records_history(pipe, repo, deliverer):
    [result] = pipe.process("website", web("s1", HOT_TEXT))

    lead = repo.get_lead(result.lead_id)
    assert result.band == "hot" and result.route == "book_meeting" and result.message_sent
    assert lead.status == LeadStatus.FOLLOW_UP_SENT
    assert lead.owner == "sales-team"
    assert lead.reason and lead.confidence is not None
    assert "Google Meet" in deliverer.sent[0]["body"]
    kinds = [a["kind"] for a in repo.activities(lead.id)]
    assert kinds[0] == "lead_created" and "message_sent" in kinds
    stages = [row["stage"] for row in repo.audit_rows(lead.id)]
    assert stages == ["prescreen", "extraction", "decision"]


def test_audit_log_masks_pii(pipe, repo):
    [result] = pipe.process("website", web("s1", HOT_TEXT + " mail me at neha@bloom.in"))
    rows = repo.audit_rows(result.lead_id)
    assert all("neha@bloom.in" not in (r["input_masked"] or "") for r in rows)


def test_replayed_webhook_creates_no_duplicates(pipe, repo, deliverer):
    payload = web("s1", HOT_TEXT)
    results = [pipe.process("website", payload)[0] for _ in range(5)]

    assert sum(not r.duplicate_event for r in results) == 1
    assert len({r.lead_id for r in results}) == 1
    assert len(repo.list_leads()) == 1
    assert len(deliverer.sent) == 1


def test_concurrent_replays_are_idempotent(pipe, repo, deliverer):
    payload = web("s-conc", HOT_TEXT)
    threads = [threading.Thread(target=pipe.process, args=("website", payload)) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert len(repo.list_leads()) == 1
    assert len(deliverer.sent) == 1


def test_same_person_on_instagram_and_website_is_one_lead(pipe, repo, deliverer):
    [ig] = pipe.process("instagram", samples.ig_dm("m1", HOT_TEXT + " email neha@bloom.in", user_id="ig_9"))
    [site] = pipe.process("website", web("s2", HOT_TEXT, email="NEHA@bloom.in"))

    assert ig.lead_id == site.lead_id
    assert len(repo.list_leads()) == 1
    assert len(deliverer.sent) == 1  # same template is never sent twice
    assert len(repo.messages(ig.lead_id)) == 2


def test_warm_lead_gets_follow_up(pipe):
    [result] = pipe.process("website", web("s3", WARM_TEXT))
    assert result.band == "warm"
    assert result.route == "warm_follow_up" and result.message_sent


def test_vague_lead_is_clarified_then_requalified_on_reply(pipe, repo):
    [first] = pipe.process("instagram", samples.ig_dm("m1", "hi 👋", user_id="ig_5"))
    assert first.route == "clarify" and first.status == "awaiting_reply"

    [second] = pipe.process("instagram", samples.ig_dm("m2", HOT_TEXT, user_id="ig_5"))
    assert second.lead_id == first.lead_id
    assert second.band == "hot"
    assert repo.get_lead(first.lead_id).clarifications_used == 1


def test_no_reply_is_finalised_conservatively(pipe, repo):
    [first] = pipe.process("instagram", samples.ig_dm("m1", "price?", user_id="ig_6"))
    assert first.status == "awaiting_reply"

    [final] = pipe.finalize_unanswered()

    assert final.lead_id == first.lead_id
    assert final.route in ("human_review", "nurture")
    assert final.band == "cold"
    assert repo.get_lead(first.lead_id).status != LeadStatus.AWAITING_REPLY


def test_opt_out_blocks_all_future_messages(pipe, repo, deliverer):
    pipe.process("instagram", samples.ig_dm("m1", "hi", user_id="ig_7"))
    [stop] = pipe.process("instagram", samples.ig_dm("m2", "STOP", user_id="ig_7"))
    [later] = pipe.process("instagram", samples.ig_dm("m3", HOT_TEXT, user_id="ig_7"))

    assert stop.status == "opted_out"
    assert later.route == "no_action"
    assert len(deliverer.sent) == 1  # only the clarifying question before the opt-out


def test_sensitive_lead_goes_to_human_without_any_message(pipe, deliverer):
    [result] = pipe.process("website", web("s4", "Your team is useless, I want a refund or I go to consumer forum"))
    assert result.route == "human_sensitive"
    assert result.status == "handed_over"
    assert deliverer.sent == []


def test_handed_over_lead_is_not_automated_again(pipe, deliverer):
    pipe.process("website", web("s5", "can I talk to a human please"))
    [again] = pipe.process("website", web("s6", HOT_TEXT))
    assert again.route == "no_action"
    assert deliverer.sent == []


def test_llm_failure_falls_back_to_heuristic_and_queues_error(repo, deliverer):
    failing = LLMExtractor([FakeLLM([LLMTimeout("t")] * 3)], sleeper=NoSleep())
    pipe = Pipeline(repo, Settings(), extractor=failing, deliverer=deliverer, sleeper=NoSleep())

    [result] = pipe.process("website", web("s7", HOT_TEXT))

    assert result.extractor == "heuristic:degraded"
    assert result.band == "hot"
    assert [e["stage"] for e in repo.errors()] == ["extraction"]


class FlakyDeliverer(SimulatedDeliverer):
    def __init__(self, failures):
        super().__init__()
        self.failures = failures

    def send(self, channel, contact, body):
        if self.failures > 0:
            self.failures -= 1
            raise DeliveryError("provider 503")
        super().send(channel, contact, body)


def test_transient_delivery_failure_is_retried(repo):
    flaky = FlakyDeliverer(failures=2)
    pipe = Pipeline(repo, Settings(), deliverer=flaky, sleeper=NoSleep())
    [result] = pipe.process("website", web("s8", WARM_TEXT))
    assert result.message_sent and len(flaky.sent) == 1


def test_persistent_delivery_failure_goes_to_error_queue_then_recovers_once(repo):
    flaky = FlakyDeliverer(failures=3)
    pipe = Pipeline(repo, Settings(), deliverer=flaky, sleeper=NoSleep())

    [result] = pipe.process("website", web("s9", WARM_TEXT))

    assert not result.message_sent
    assert result.status == "scored"
    assert [e["stage"] for e in repo.errors()] == ["delivery"]
    assert retry_failed(repo, flaky, sleeper=NoSleep()) == 1
    assert retry_failed(repo, flaky, sleeper=NoSleep()) == 0
    assert len(flaky.sent) == 1
    assert repo.get_lead(result.lead_id).status == LeadStatus.FOLLOW_UP_SENT


def test_hot_lead_with_failed_delivery_is_handed_to_sales(repo):
    pipe = Pipeline(repo, Settings(), deliverer=FlakyDeliverer(failures=99), sleeper=NoSleep())
    [result] = pipe.process("website", web("s10", HOT_TEXT))
    assert result.route == "human_review" and result.status == "handed_over"


class FlakyRepo(Repository):
    def __init__(self, failures):
        super().__init__(":memory:")
        self.failures = failures

    def resolve_lead(self, lead):
        if self.failures > 0:
            self.failures -= 1
            raise sqlite3.OperationalError("database is locked")
        return super().resolve_lead(lead)


def test_crm_write_is_retried(deliverer):
    repo = FlakyRepo(failures=2)
    pipe = Pipeline(repo, Settings(), deliverer=deliverer, sleeper=NoSleep())
    [result] = pipe.process("website", web("s11", HOT_TEXT))
    assert result.lead_id and not result.errors


def test_crm_outage_queues_error_and_releases_event_for_replay(deliverer):
    repo = FlakyRepo(failures=3)
    pipe = Pipeline(repo, Settings(), deliverer=deliverer, sleeper=NoSleep())

    [failed] = pipe.process("website", web("s12", HOT_TEXT))
    assert failed.errors and repo.errors()[0]["stage"] == "crm_write"

    [replayed] = pipe.process("website", web("s12", HOT_TEXT))
    assert not replayed.duplicate_event and replayed.lead_id


def test_message_cap_is_enforced(repo, deliverer):
    pipe = Pipeline(repo, Settings(max_automated_messages=1), deliverer=deliverer, sleeper=NoSleep())
    pipe.process("instagram", samples.ig_dm("m1", "hello", user_id="ig_8"))
    pipe.process("instagram", samples.ig_dm("m2", WARM_TEXT, user_id="ig_8"))
    assert len(deliverer.sent) == 1
