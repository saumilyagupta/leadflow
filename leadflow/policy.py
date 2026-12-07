"""Outbound messaging rules, checked in code immediately before anything is queued."""
from typing import Optional, Sequence

from leadflow.config import Settings
from leadflow.models import LeadStatus


def send_blocker(
    status: LeadStatus,
    template: str,
    sent_templates: Sequence[str],
    settings: Settings,
) -> Optional[str]:
    """Return why a message must NOT be sent, or None if it is allowed."""
    if status == LeadStatus.OPTED_OUT:
        return "lead opted out"
    if status == LeadStatus.HANDED_OVER:
        return "lead is owned by a human"
    if len(sent_templates) >= settings.max_automated_messages:
        return "automated message cap reached ({})".format(settings.max_automated_messages)
    if template in sent_templates:
        return "template already sent to this lead"
    return None
