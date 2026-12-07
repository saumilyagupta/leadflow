import pytest
from hypothesis import given
from hypothesis import strategies as st

from leadflow.models import Band, Channel, Contact, Extraction, Intent, ServiceCategory
from leadflow.scoring import HOT_THRESHOLD, score

EMAIL = Contact(email="a@b.co")
IG_ONLY = Contact(ig_user_id="igsid_1")


def ex(**kwargs):
    base = {"service_category": ServiceCategory.WEBSITE, "intent": Intent.PURCHASE}
    base.update(kwargs)
    return Extraction(**base)


@pytest.mark.parametrize(
    "extraction,contact,channel,expected",
    [
        (ex(budget_inr=200000, timeline_days=14, is_decision_maker=True), EMAIL, Channel.WEB_FORM, Band.HOT),
        (ex(budget_inr=150000, timeline_days=30), EMAIL, Channel.WEB_FORM, Band.HOT),
        (ex(), EMAIL, Channel.WEB_FORM, Band.WARM),
        (ex(), IG_ONLY, Channel.IG_DM, Band.WARM),
        (ex(timeline_days=180), IG_ONLY, Channel.IG_COMMENT, Band.WARM),
        (ex(service_category=ServiceCategory.NONE), IG_ONLY, Channel.IG_COMMENT, Band.COLD),
        (ex(intent=Intent.EXPLORING, service_category=ServiceCategory.NONE), EMAIL, Channel.WEB_FORM, Band.COLD),
    ],
)
def test_rubric_table(extraction, contact, channel, expected):
    assert score(extraction, channel, contact).band == expected


@pytest.mark.parametrize("intent", [Intent.SPAM, Intent.STUDENT_OR_JOB])
def test_disqualifying_intents_are_cold_with_high_confidence(intent):
    result = score(ex(intent=intent, budget_inr=500000), Channel.WEB_FORM, EMAIL)
    assert result.band == Band.COLD
    assert result.disqualified
    assert result.confidence >= 0.8


def test_out_of_scope_service_is_disqualified():
    result = score(ex(service_category=ServiceCategory.OTHER), Channel.WEB_FORM, EMAIL)
    assert result.disqualified and result.band == Band.COLD


def test_urgent_decision_maker_floor_protects_hot_recall():
    result = score(ex(timeline_days=7, is_decision_maker=True), Channel.IG_COMMENT, Contact())
    assert result.band == Band.HOT
    assert result.points >= HOT_THRESHOLD


def test_near_hot_flagged_just_below_threshold():
    result = score(ex(budget_inr=50000), Channel.WEB_FORM, EMAIL)  # 30+15+10+5 = 60
    assert result.band == Band.WARM
    assert result.near_hot


def test_missing_data_lowers_confidence_not_points():
    full = score(ex(budget_inr=200000, timeline_days=10, is_decision_maker=True), Channel.WEB_FORM, EMAIL)
    sparse = score(ex(), Channel.WEB_FORM, EMAIL, message_words=3)
    assert full.confidence > sparse.confidence
    assert sparse.missing_fields == ["budget", "timeline", "decision_maker"]


def test_dropped_fields_and_fallback_reduce_confidence():
    base = score(ex(budget_inr=200000), Channel.WEB_FORM, EMAIL)
    degraded = score(ex(budget_inr=200000), Channel.WEB_FORM, EMAIL, dropped_fields=["company"], used_fallback=True)
    assert degraded.confidence < base.confidence


def test_reason_mentions_signals_used():
    result = score(ex(budget_inr=200000, timeline_days=14, is_decision_maker=True), Channel.WEB_FORM, EMAIL)
    assert "budget" in result.reason and "decision-maker" in result.reason


budgets = st.one_of(st.none(), st.integers(min_value=0, max_value=10000000))
timelines = st.one_of(st.none(), st.integers(min_value=0, max_value=720))
dms = st.sampled_from([None, True, False])


@given(budgets, timelines, dms)
def test_adding_a_budget_never_lowers_the_score(budget, timeline, dm):
    without = score(ex(timeline_days=timeline, is_decision_maker=dm), Channel.WEB_FORM, EMAIL)
    with_budget = score(
        ex(budget_inr=budget, timeline_days=timeline, is_decision_maker=dm), Channel.WEB_FORM, EMAIL
    )
    assert with_budget.points >= without.points


@given(budgets, timelines, dms)
def test_confidence_and_points_always_in_range(budget, timeline, dm):
    result = score(ex(budget_inr=budget, timeline_days=timeline, is_decision_maker=dm), Channel.IG_DM, IG_ONLY)
    assert 0 <= result.points <= 100
    assert 0.0 <= result.confidence <= 1.0


def test_regression_no_rush_lead_is_capped_below_near_hot():
    """Eval case N3: owner + small budget + 'next year' was sent to human review as near-hot."""
    result = score(ex(budget_inr=40000, timeline_days=365, is_decision_maker=True), Channel.WEB_FORM, EMAIL)
    assert result.band == Band.WARM
    assert not result.near_hot
    assert "no rush" in result.reason
