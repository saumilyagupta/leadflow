"""Routing policy: turns (prescreen, score, lead state) into one Decision.

Order matters and encodes the safety priorities:
opt-out > sensitive > support issue > disqualified > hot > near-hot > clarify > low confidence
> warm > cold.
"""
from dataclasses import dataclass

from leadflow.config import Settings
from leadflow.models import (
    Band,
    Contact,
    Decision,
    Extraction,
    Intent,
    LeadStatus,
    PrescreenResult,
    Route,
    ScoreResult,
    ServiceCategory,
)


@dataclass(frozen=True)
class LeadContext:
    contact: Contact
    clarifications_used: int = 0
    messages_sent: int = 0
    allow_clarify: bool = True  # False when finalising a lead that never replied


def _clarify_template(score: ScoreResult, ex: Extraction):
    if ex.intent == Intent.EXPLORING:
        return None  # "just browsing" is an answer, not missing data; do not pester
    if ex.service_category == ServiceCategory.NONE:
        return "clarify_need"
    if "budget" in score.missing_fields and "timeline" in score.missing_fields:
        return "clarify_budget_timeline"
    return None


def decide(
    pre: PrescreenResult,
    score: ScoreResult,
    ex: Extraction,
    ctx: LeadContext,
    settings: Settings,
) -> Decision:
    if pre.opt_out:
        return Decision(
            route=Route.OPT_OUT,
            target_status=LeadStatus.OPTED_OUT,
            reason="lead asked not to be contacted",
        )
    if pre.sensitive:
        return Decision(
            route=Route.HUMAN_SENSITIVE,
            target_status=LeadStatus.HANDED_OVER,
            owner=settings.owner_review,
            reason="sensitive: " + ", ".join(pre.sensitive_reasons),
        )
    if ex is not None and ex.intent == Intent.SUPPORT:
        # Existing customer with a problem (often a complaint the regexes missed: other
        # languages, sarcasm). Never answer it with sales automation.
        return Decision(
            route=Route.HUMAN_SENSITIVE,
            target_status=LeadStatus.HANDED_OVER,
            owner=settings.owner_review,
            reason="existing-customer support issue (intent=support)",
        )
    if score.disqualified:
        return Decision(
            route=Route.PARK, target_status=LeadStatus.CLOSED, reason=score.reason
        )

    low_confidence = score.confidence < settings.min_confidence
    if score.band == Band.HOT:
        if low_confidence:
            return Decision(
                route=Route.HUMAN_REVIEW,
                target_status=LeadStatus.HANDED_OVER,
                owner=settings.owner_sales,
                reason="hot candidate with low confidence ({}); human confirms".format(
                    score.confidence
                ),
            )
        return Decision(
            route=Route.BOOK_MEETING,
            target_status=LeadStatus.FOLLOW_UP_SENT,
            template="book_meeting",
            owner=settings.owner_sales,
            reason=score.reason,
        )
    if score.near_hot:
        return Decision(
            route=Route.HUMAN_REVIEW,
            target_status=LeadStatus.HANDED_OVER,
            owner=settings.owner_sales,
            reason="near-hot ({} pts); human review protects hot recall".format(score.points),
        )

    clarify_template = _clarify_template(score, ex)
    can_clarify = (
        ctx.allow_clarify
        and clarify_template is not None
        and ctx.clarifications_used < settings.max_clarification_rounds
        and ctx.contact.is_reachable()
    )
    if can_clarify:
        return Decision(
            route=Route.CLARIFY,
            target_status=LeadStatus.AWAITING_REPLY,
            template=clarify_template,
            reason="missing " + ", ".join(score.missing_fields),
        )
    if low_confidence:
        return Decision(
            route=Route.HUMAN_REVIEW,
            target_status=LeadStatus.HANDED_OVER,
            owner=settings.owner_review,
            reason="low confidence ({})".format(score.confidence),
        )
    if score.band == Band.WARM:
        return Decision(
            route=Route.WARM_FOLLOW_UP,
            target_status=LeadStatus.FOLLOW_UP_SENT,
            template="warm_follow_up",
            reason=score.reason,
        )
    return Decision(route=Route.NURTURE, target_status=LeadStatus.NURTURE, reason=score.reason)
