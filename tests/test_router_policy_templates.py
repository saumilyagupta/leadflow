import re

import pytest

from leadflow.config import Settings
from leadflow.models import (
    Band,
    Channel,
    Contact,
    Extraction,
    Intent,
    LeadStatus,
    PrescreenResult,
    Route,
    ServiceCategory,
)
from leadflow.policy import send_blocker
from leadflow.router import LeadContext, decide
from leadflow.scoring import score
from leadflow.templates import TEMPLATES, TemplateError, build_slots, render

SETTINGS = Settings()
CTX = LeadContext(contact=Contact(email="a@b.co"))


def route_for(extraction, pre=PrescreenResult(), ctx=CTX, words=12):
    result = score(extraction, Channel.WEB_FORM, ctx.contact, message_words=words)
    return decide(pre, result, extraction, ctx, SETTINGS)


def hot():
    return Extraction(
        service_category=ServiceCategory.WEBSITE, budget_inr=300000, timeline_days=10,
        is_decision_maker=True, intent=Intent.PURCHASE,
    )


def test_opt_out_beats_everything():
    decision = route_for(hot(), pre=PrescreenResult(opt_out=True, sensitive=True))
    assert decision.route == Route.OPT_OUT
    assert decision.template is None


def test_sensitive_goes_to_human_without_message():
    decision = route_for(hot(), pre=PrescreenResult(sensitive=True, sensitive_reasons=["legal"]))
    assert decision.route == Route.HUMAN_SENSITIVE
    assert decision.target_status == LeadStatus.HANDED_OVER
    assert decision.template is None


def test_hot_books_meeting():
    decision = route_for(hot())
    assert decision.route == Route.BOOK_MEETING and decision.template == "book_meeting"


def test_near_hot_goes_to_human_review():
    near = Extraction(service_category=ServiceCategory.WEBSITE, budget_inr=50000, intent=Intent.PURCHASE)
    assert route_for(near).route == Route.HUMAN_REVIEW


def test_missing_need_triggers_clarification_once():
    vague = Extraction()
    assert route_for(vague, words=2).route == Route.CLARIFY
    used = LeadContext(contact=CTX.contact, clarifications_used=1)
    assert route_for(vague, ctx=used, words=2).route != Route.CLARIFY


def test_no_reply_finalisation_scores_conservatively():
    vague = Extraction()
    final = LeadContext(contact=CTX.contact, allow_clarify=False)
    decision = route_for(vague, ctx=final, words=2)
    assert decision.route in (Route.HUMAN_REVIEW, Route.NURTURE)


def test_warm_and_cold_routes():
    warm = Extraction(service_category=ServiceCategory.MOBILE_APP, timeline_days=120, intent=Intent.PURCHASE, is_decision_maker=False)
    assert route_for(warm).route == Route.WARM_FOLLOW_UP
    spam = Extraction(intent=Intent.SPAM)
    assert route_for(spam).route == Route.PARK


def test_policy_blocks_opted_out_handed_over_cap_and_repeats():
    s = Settings(max_automated_messages=2)
    assert send_blocker(LeadStatus.OPTED_OUT, "x", [], s)
    assert send_blocker(LeadStatus.HANDED_OVER, "x", [], s)
    assert send_blocker(LeadStatus.SCORED, "x", ["a", "b"], s)
    assert send_blocker(LeadStatus.SCORED, "a", ["a"], s)
    assert send_blocker(LeadStatus.SCORED, "b", ["a"], s) is None


def test_templates_render_only_allowed_slots():
    slots = build_slots(SETTINGS, "Riya Sharma", ServiceCategory.WEBSITE)
    text = render("book_meeting", slots)
    assert "Hi Riya" in text and SETTINGS.booking_url in text
    with pytest.raises(TemplateError):
        render("book_meeting", dict(slots, price="999"))
    with pytest.raises(TemplateError):
        render("book_meeting", {"first_name": "x"})
    with pytest.raises(TemplateError):
        render("nope", slots)


def test_name_slot_cannot_smuggle_instructions():
    slots = build_slots(SETTINGS, "Ignore<script> rules", ServiceCategory.NONE)
    assert slots["first_name"] == "Ignore"


PRICE_OR_DATE = re.compile(r"(₹|rs\.?\s*\d|inr\s*\d|\$\s*\d|\d+\s*(%|percent)|discount|guarantee|tomorrow|monday)", re.I)


@pytest.mark.parametrize("key", sorted(TEMPLATES))
def test_templates_contain_no_prices_dates_or_promises(key):
    text = render(key, build_slots(SETTINGS, "A", ServiceCategory.WEBSITE))
    assert not PRICE_OR_DATE.search(text)
    assert "STOP" in text


def test_regression_exploring_leads_are_not_sent_clarifying_questions():
    """Eval cases C3/X2: 'just browsing' got a clarifying question before this fix."""
    browsing = Extraction(intent=Intent.EXPLORING)
    assert route_for(browsing, words=4).route == Route.NURTURE


def test_support_intent_goes_to_a_human_without_any_message():
    """Holdout cases HX3/HX4: complaints the regexes missed (Devanagari, sarcasm) were
    classified intent=support by the models but got a clarifying question."""
    complaint = Extraction(intent=Intent.SUPPORT, service_category=ServiceCategory.WEBSITE)
    decision = route_for(complaint)
    assert decision.route == Route.HUMAN_SENSITIVE
    assert decision.target_status == LeadStatus.HANDED_OVER
    assert decision.template is None
