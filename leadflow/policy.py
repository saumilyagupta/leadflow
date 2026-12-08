"""Outbound messaging rules, checked in code immediately before anything is queued."""
from datetime import datetime, timedelta
from typing import Optional, Sequence, Tuple

from leadflow.config import Settings
from leadflow.models import LeadStatus


DEFERRABLE_TEMPLATES = frozenset({"warm_follow_up"})  # promotional; replies and booking links are never held


def parse_quiet_hours(spec: str) -> Tuple[int, int]:
    """'21:00-09:00' -> (start, end) as minutes after midnight."""
    try:
        start, end = spec.split("-")
        bounds = []
        for part in (start, end):
            hours, minutes = part.split(":")
            if not (0 <= int(hours) < 24 and 0 <= int(minutes) < 60):
                raise ValueError
            bounds.append(int(hours) * 60 + int(minutes))
        return bounds[0], bounds[1]
    except ValueError:
        raise ValueError("quiet hours must look like HH:MM-HH:MM, got " + repr(spec))


def in_quiet_hours(settings: Settings, now_utc: datetime) -> bool:
    if not settings.quiet_hours:
        return False
    start, end = parse_quiet_hours(settings.quiet_hours)
    local = now_utc + timedelta(minutes=settings.quiet_utc_offset_min)
    minute = local.hour * 60 + local.minute
    if start <= end:
        return start <= minute < end
    return minute >= start or minute < end


def defer_reason(template: str, settings: Settings, now_utc: datetime) -> Optional[str]:
    if template in DEFERRABLE_TEMPLATES and in_quiet_hours(settings, now_utc):
        return "quiet hours ({})".format(settings.quiet_hours)
    return None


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
