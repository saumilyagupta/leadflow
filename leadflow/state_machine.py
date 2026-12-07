"""Lead status flow. Transitions are enforced here in code, never by a prompt."""
from typing import Dict, FrozenSet

from leadflow.models import LeadStatus as S


class InvalidTransition(Exception):
    def __init__(self, current: S, target: S):
        super().__init__("illegal status transition {} -> {}".format(current.value, target.value))
        self.current = current
        self.target = target


# Every status a lead can move to from a given status. OPTED_OUT is terminal.
ALLOWED: Dict[S, FrozenSet[S]] = {
    S.NEW: frozenset({S.QUALIFYING, S.HANDED_OVER, S.OPTED_OUT}),
    S.QUALIFYING: frozenset({S.AWAITING_REPLY, S.SCORED, S.HANDED_OVER, S.OPTED_OUT}),
    S.AWAITING_REPLY: frozenset({S.QUALIFYING, S.SCORED, S.HANDED_OVER, S.OPTED_OUT}),
    S.SCORED: frozenset(
        {S.FOLLOW_UP_SENT, S.NURTURE, S.HANDED_OVER, S.CLOSED, S.OPTED_OUT}
    ),
    S.FOLLOW_UP_SENT: frozenset({S.QUALIFYING, S.HANDED_OVER, S.CLOSED, S.OPTED_OUT}),
    S.NURTURE: frozenset({S.QUALIFYING, S.HANDED_OVER, S.CLOSED, S.OPTED_OUT}),
    S.HANDED_OVER: frozenset({S.CLOSED, S.OPTED_OUT}),
    S.CLOSED: frozenset({S.QUALIFYING, S.OPTED_OUT}),
    S.OPTED_OUT: frozenset(),
}

# Statuses where a new inbound message re-starts automated qualification.
REQUALIFIABLE = frozenset({S.NEW, S.AWAITING_REPLY, S.FOLLOW_UP_SENT, S.NURTURE, S.CLOSED})


def can_transition(current: S, target: S) -> bool:
    return target in ALLOWED[current]


def transition(current: S, target: S) -> S:
    """Return the new status or raise InvalidTransition."""
    if not can_transition(current, target):
        raise InvalidTransition(current, target)
    return target


def is_automation_allowed(status: S) -> bool:
    """Humans own handed-over leads; opted-out leads are never contacted."""
    return status not in (S.HANDED_OVER, S.OPTED_OUT)
