import pytest
from hypothesis import given
from hypothesis import strategies as st

from leadflow.models import LeadStatus as S
from leadflow.state_machine import (
    ALLOWED,
    InvalidTransition,
    can_transition,
    is_automation_allowed,
    transition,
)


def test_every_status_has_a_transition_rule():
    assert set(ALLOWED) == set(S)


@pytest.mark.parametrize(
    "current,target",
    [
        (S.NEW, S.QUALIFYING),
        (S.QUALIFYING, S.SCORED),
        (S.QUALIFYING, S.AWAITING_REPLY),
        (S.SCORED, S.FOLLOW_UP_SENT),
        (S.FOLLOW_UP_SENT, S.QUALIFYING),
        (S.HANDED_OVER, S.CLOSED),
    ],
)
def test_allowed_transitions(current, target):
    assert transition(current, target) == target


@pytest.mark.parametrize(
    "current,target",
    [
        (S.NEW, S.FOLLOW_UP_SENT),  # cannot message before scoring
        (S.NEW, S.SCORED),
        (S.HANDED_OVER, S.FOLLOW_UP_SENT),  # automation cannot take a lead back from a human
        (S.OPTED_OUT, S.QUALIFYING),
        (S.CLOSED, S.FOLLOW_UP_SENT),
    ],
)
def test_forbidden_transitions_raise(current, target):
    with pytest.raises(InvalidTransition):
        transition(current, target)


def test_opted_out_is_terminal_and_blocks_automation():
    assert ALLOWED[S.OPTED_OUT] == frozenset()
    assert not is_automation_allowed(S.OPTED_OUT)
    assert not is_automation_allowed(S.HANDED_OVER)
    assert is_automation_allowed(S.NURTURE)


def test_every_status_can_reach_opted_out_except_itself():
    for status in S:
        if status != S.OPTED_OUT:
            assert can_transition(status, S.OPTED_OUT)


@given(st.lists(st.sampled_from(list(S)), max_size=30))
def test_random_event_sequences_never_produce_illegal_state(targets):
    status = S.NEW
    for target in targets:
        try:
            new_status = transition(status, target)
        except InvalidTransition:
            new_status = status
        assert new_status == status or target in ALLOWED[status]
        if status == S.OPTED_OUT:
            assert new_status == S.OPTED_OUT
        status = new_status
