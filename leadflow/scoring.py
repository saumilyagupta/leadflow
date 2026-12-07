"""Deterministic Hot/Warm/Cold rubric.

The score is a pure function of validated extraction fields plus channel metadata. It
never reads the raw lead message, which is what makes it immune to "mark me hot" style
prompt injection. See docs/scoring_rubric.md for the business rationale of each weight.
"""
from typing import Iterable, List, Tuple

from leadflow.models import (
    IN_SCOPE_SERVICES,
    Band,
    Channel,
    Contact,
    Extraction,
    Intent,
    ScoreResult,
    ServiceCategory,
)

HOT_THRESHOLD = 65
WARM_THRESHOLD = 35
NEAR_HOT_MARGIN = 10  # leads in [55, 65) go to a human instead of silently becoming Warm
BOUNDARY_MARGIN = 5
MAX_POINTS = 100

NEED_IN_SCOPE = 30
BUDGET_TIERS: Tuple[Tuple[int, int], ...] = ((100000, 25), (30000, 15), (1, 5))
TIMELINE_TIERS: Tuple[Tuple[int, int], ...] = ((30, 20), (90, 12))
TIMELINE_LONG = 4
DECISION_MAKER_YES = 15
DECISION_MAKER_NO = 5
CONTACT_DIRECT = 10
CONTACT_SOCIAL_ONLY = 5
CHANNEL_POINTS = {
    Channel.WEB_FORM: 5,
    Channel.IG_LEAD_FORM: 5,
    Channel.IG_DM: 3,
    Channel.IG_COMMENT: 0,
}
EXPLORING_PENALTY = -10
URGENT_DAYS = 30
NO_RUSH_DAYS = 180  # an explicit "next year / no rush" lead is at most Warm, never near-hot

DISQUALIFYING_INTENTS = {
    Intent.SPAM: "spam or solicitation",
    Intent.STUDENT_OR_JOB: "student / job seeker, not a buyer",
}
SHORT_MESSAGE_WORDS = 5


def _budget_points(budget_inr):
    if budget_inr is None:
        return 0
    for minimum, points in BUDGET_TIERS:
        if budget_inr >= minimum:
            return points
    return 0


def _timeline_points(days):
    if days is None:
        return 0
    for maximum, points in TIMELINE_TIERS:
        if days <= maximum:
            return points
    return TIMELINE_LONG


def _contact_points(contact: Contact) -> int:
    if contact.email or contact.phone:
        return CONTACT_DIRECT
    if contact.ig_user_id or contact.ig_handle:
        return CONTACT_SOCIAL_ONLY
    return 0


def _signals(ex: Extraction, channel: Channel, contact: Contact) -> dict:
    dm_points = {True: DECISION_MAKER_YES, False: DECISION_MAKER_NO, None: 0}
    return {
        "need": NEED_IN_SCOPE if ex.service_category in IN_SCOPE_SERVICES else 0,
        "budget": _budget_points(ex.budget_inr),
        "timeline": _timeline_points(ex.timeline_days),
        "decision_maker": dm_points[ex.is_decision_maker],
        "contact": _contact_points(contact),
        "channel": CHANNEL_POINTS.get(channel, 0),
        "exploring": EXPLORING_PENALTY if ex.intent == Intent.EXPLORING else 0,
    }


def missing_fields(ex: Extraction) -> List[str]:
    missing = []
    if ex.service_category == ServiceCategory.NONE:
        missing.append("need")
    if ex.budget_inr is None:
        missing.append("budget")
    if ex.timeline_days is None:
        missing.append("timeline")
    if ex.is_decision_maker is None:
        missing.append("decision_maker")
    return missing


def _band_for(points: int) -> Band:
    if points >= HOT_THRESHOLD:
        return Band.HOT
    if points >= WARM_THRESHOLD:
        return Band.WARM
    return Band.COLD


def _is_urgent_buyer(ex: Extraction) -> bool:
    """Hard floor protecting Hot recall: decision-maker + urgent + in-scope need."""
    return (
        ex.is_decision_maker is True
        and ex.timeline_days is not None
        and ex.timeline_days <= URGENT_DAYS
        and ex.service_category in IN_SCOPE_SERVICES
    )


def _confidence(
    ex: Extraction,
    points: int,
    message_words: int,
    dropped: List[str],
    used_fallback: bool,
) -> float:
    known = 4 - len(missing_fields(ex))
    conf = 0.35 + 0.5 * known / 4
    if ex.intent == Intent.EXPLORING:
        conf = max(conf, 0.65)  # "just browsing" is an explicit, reliable cold signal
    if min(abs(points - HOT_THRESHOLD), abs(points - WARM_THRESHOLD)) < BOUNDARY_MARGIN:
        conf -= 0.1
    if message_words < SHORT_MESSAGE_WORDS:
        conf -= 0.15
    conf -= min(0.2, 0.1 * len(dropped))
    if used_fallback:
        conf -= 0.1
    return round(max(0.05, min(0.95, conf)), 2)


def _reason(band: Band, points: int, ex: Extraction, signals: dict) -> str:
    parts = []
    if signals["need"]:
        parts.append("in-scope need ({})".format(ex.service_category.value))
    if ex.budget_inr is not None:
        parts.append("budget ~INR {:,}".format(ex.budget_inr))
    if ex.timeline_days is not None:
        parts.append("timeline ~{} days".format(ex.timeline_days))
    if ex.is_decision_maker:
        parts.append("decision-maker")
    if signals["exploring"]:
        parts.append("only exploring")
    if not parts:
        parts.append("no qualifying signals")
    return "{} ({} pts): {}".format(band.value.title(), points, ", ".join(parts))


def score(
    ex: Extraction,
    channel: Channel,
    contact: Contact,
    message_words: int = 10,
    dropped_fields: Iterable[str] = (),
    used_fallback: bool = False,
) -> ScoreResult:
    dropped = list(dropped_fields)
    missing = missing_fields(ex)

    if ex.intent in DISQUALIFYING_INTENTS or ex.service_category == ServiceCategory.OTHER:
        why = DISQUALIFYING_INTENTS.get(ex.intent, "request outside our services")
        return ScoreResult(
            band=Band.COLD,
            points=0,
            confidence=0.75 if used_fallback else 0.85,
            reason="Cold (disqualified): " + why,
            signals={"disqualified": 1},
            missing_fields=missing,
            disqualified=True,
        )

    signals = _signals(ex, channel, contact)
    points = max(0, min(MAX_POINTS, sum(signals.values())))
    if _is_urgent_buyer(ex):
        points = max(points, HOT_THRESHOLD)
    no_rush = ex.timeline_days is not None and ex.timeline_days > NO_RUSH_DAYS
    if no_rush:
        points = min(points, HOT_THRESHOLD - NEAR_HOT_MARGIN - 1)
    band = _band_for(points)
    return ScoreResult(
        band=band,
        points=points,
        confidence=_confidence(ex, points, message_words, dropped, used_fallback),
        reason=_reason(band, points, ex, signals) + ("; capped: no rush" if no_rush else ""),
        signals=signals,
        missing_fields=missing,
        near_hot=band != Band.HOT and points >= HOT_THRESHOLD - NEAR_HOT_MARGIN,
    )
