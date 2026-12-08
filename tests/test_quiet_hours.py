from datetime import datetime, timezone

import pytest

from leadflow import samples
from leadflow.config import Settings
from leadflow.delivery import SimulatedDeliverer, retry_failed
from leadflow.extractor import HeuristicExtractor
from leadflow.models import LeadStatus
from leadflow.pipeline import Pipeline
from leadflow.policy import in_quiet_hours, parse_quiet_hours
from leadflow.repository import Repository
from tests.fakes import NoSleep

WARM_TEXT = "Interested in a mobile app for a clinic, will decide budget later, maybe in 4 months"
HOT_TEXT = "I'm the founder of Bloom Cafe. Need an ecommerce website, budget 3 lakh, launch ASAP"
IST = 330


def utc(hour, minute=0):
    return datetime(2026, 12, 8, hour, minute, tzinfo=timezone.utc)


def test_parse_accepts_hh_mm_ranges_and_rejects_garbage():
    assert parse_quiet_hours("21:00-09:00") == (21 * 60, 9 * 60)
    for bad in ("", "21-9", "25:00-09:00", "21:00", "a-b"):
        with pytest.raises(ValueError):
            parse_quiet_hours(bad)


def test_overnight_window_wraps_midnight_in_the_configured_timezone():
    s = Settings(quiet_hours="21:00-09:00", quiet_utc_offset_min=IST)
    assert in_quiet_hours(s, utc(16, 0))       # 21:30 IST
    assert in_quiet_hours(s, utc(2, 0))        # 07:30 IST
    assert not in_quiet_hours(s, utc(5, 0))    # 10:30 IST
    assert not in_quiet_hours(s, utc(15, 0))   # 20:30 IST


def test_same_day_window_and_disabled_default():
    s = Settings(quiet_hours="13:00-14:00", quiet_utc_offset_min=0)
    assert in_quiet_hours(s, utc(13, 30)) and not in_quiet_hours(s, utc(14, 0))
    assert not in_quiet_hours(Settings(), utc(3, 0))


def make(now, quiet="21:00-09:00"):
    repo = Repository(":memory:")
    deliverer = SimulatedDeliverer()
    settings = Settings(quiet_hours=quiet, quiet_utc_offset_min=IST)
    clock = {"now": now}
    pipe = Pipeline(repo, settings, extractor=HeuristicExtractor(), deliverer=deliverer, sleeper=NoSleep(),
                    clock=lambda: clock["now"])
    return pipe, repo, deliverer, clock, settings


def web(sid, text):
    return samples.web_form(sid, text, name="Neha Rao", email="neha@bloom.in")


def test_warm_follow_up_is_deferred_overnight_and_sent_by_the_retry_job_in_the_morning():
    pipe, repo, deliverer, clock, settings = make(utc(18, 0))   # 23:30 IST

    [result] = pipe.process("website", web("q1", WARM_TEXT))

    assert result.route == "warm_follow_up" and not result.message_sent
    assert deliverer.sent == []
    assert repo.get_lead(result.lead_id).status == LeadStatus.SCORED
    assert [m["status"] for m in repo.outbox(result.lead_id)] == ["pending"]
    assert "message_deferred" in [a["kind"] for a in repo.activities(result.lead_id)]

    assert retry_failed(repo, deliverer, sleeper=NoSleep(), settings=settings, now=utc(18, 30)) == 0
    assert retry_failed(repo, deliverer, sleeper=NoSleep(), settings=settings, now=utc(4, 0)) == 1
    assert repo.get_lead(result.lead_id).status == LeadStatus.FOLLOW_UP_SENT
    assert len(deliverer.sent) == 1


def test_warm_follow_up_sends_immediately_in_daytime():
    pipe, repo, deliverer, _, _ = make(utc(6, 0))               # 11:30 IST

    [result] = pipe.process("website", web("q2", WARM_TEXT))

    assert result.message_sent and len(deliverer.sent) == 1


def test_a_hot_leads_booking_message_is_never_deferred():
    pipe, repo, deliverer, _, _ = make(utc(18, 0))

    [result] = pipe.process("website", web("q3", HOT_TEXT))

    assert result.route == "book_meeting" and result.message_sent


def test_opted_out_lead_is_not_sent_a_deferred_message_later():
    pipe, repo, deliverer, _, settings = make(utc(18, 0))
    [result] = pipe.process("website", web("q4", WARM_TEXT))
    repo.set_status(result.lead_id, LeadStatus.OPTED_OUT)

    assert retry_failed(repo, deliverer, sleeper=NoSleep(), settings=settings, now=utc(4, 0)) == 0
    assert deliverer.sent == []


def test_a_malformed_quiet_hours_spec_fails_at_startup_not_per_lead():
    from leadflow.factory import build_pipeline

    with pytest.raises(ValueError):
        build_pipeline(Settings(quiet_hours="9pm-9am", db_path=":memory:"))


def test_deferred_message_is_dropped_if_the_cap_was_reached_in_the_meantime():
    pipe, repo, deliverer, _, settings = make(utc(18, 0))
    [result] = pipe.process("website", web("q5", WARM_TEXT))
    repo.enqueue_message(result.lead_id, "book_meeting", "email", "book a slot")
    tight = Settings(quiet_hours=settings.quiet_hours, quiet_utc_offset_min=IST, max_automated_messages=1)

    retry_failed(repo, deliverer, sleeper=NoSleep(), settings=tight, now=utc(4, 0))

    by_template = {m["template"]: m["status"] for m in repo.outbox(result.lead_id)}
    assert by_template["warm_follow_up"] == "blocked" and by_template["book_meeting"] == "sent" 
