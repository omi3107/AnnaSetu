"""Job lifecycle, Share progress and Claim rules (jobs-tracking 01; D75, D88, D89)."""

import pytest

from annasetu.config.loader import load_config
from annasetu.domain.jobs import (
    ClaimError,
    InvalidTransition,
    JobRules,
    claim,
    job_transition,
    share_progress,
)

RULES = JobRules.from_config(load_config("job_rules_v1"))

ALLOWED = [
    ("ASSIGNED", "PICKED_UP"),
    ("ASSIGNED", "REJECTED_AT_PICKUP"),
    ("ASSIGNED", "CANCELLED"),
    ("PICKED_UP", "HANDED_OVER"),
    ("PICKED_UP", "DISCARDED"),
    ("HANDED_OVER", "DELIVERED"),
    ("HANDED_OVER", "DISCARDED"),
]
TERMINAL = ["DELIVERED", "REJECTED_AT_PICKUP", "DISCARDED", "CANCELLED"]
STATES = ["ASSIGNED", "PICKED_UP", "HANDED_OVER", *TERMINAL]


@pytest.mark.parametrize(("state", "new"), ALLOWED)
def test_allowed_transitions(state, new):
    assert job_transition(state, new) == new


@pytest.mark.parametrize(
    ("state", "new"),
    [(s, n) for s in STATES for n in STATES if (s, n) not in ALLOWED],
)
def test_other_transitions_are_invalid(state, new):
    with pytest.raises(InvalidTransition) as e:
        job_transition(state, new)
    assert e.value.code == "INVALID_TRANSITION"


@pytest.mark.parametrize("state", TERMINAL)
def test_terminal_states_never_reopen(state):
    for new in STATES:
        with pytest.raises(InvalidTransition):
            job_transition(state, new)


def job(state, plates, actual=None):
    j = {"state": state, "plates": plates}
    if actual is not None:
        j["platesActual"] = actual
    return j


SHARE = {"state": "ACCEPTED", "platesAccepted": 150}


@pytest.mark.parametrize(
    ("jobs", "claimed", "picked", "delivered", "unclaimed", "completed"),
    [
        ([], 0, 0, 0, 150, False),
        ([job("ASSIGNED", 40)], 40, 0, 0, 110, False),
        ([job("CANCELLED", 40)], 0, 0, 0, 150, False),
        ([job("PICKED_UP", 40, 35), job("ASSIGNED", 110)], 150, 35, 0, 0, False),
        ([job("HANDED_OVER", 40, 35)], 40, 35, 0, 110, False),
        ([job("DELIVERED", 100, 95), job("DELIVERED", 50)], 150, 145, 145, 0, True),
        ([job("DELIVERED", 100), job("REJECTED_AT_PICKUP", 50)], 150, 100, 100, 0, True),
        ([job("DISCARDED", 100, 90), job("DELIVERED", 50)], 150, 140, 50, 0, True),
        ([job("DELIVERED", 100), job("CANCELLED", 50)], 100, 100, 100, 50, False),
    ],
)
def test_share_progress(jobs, claimed, picked, delivered, unclaimed, completed):
    p = share_progress(SHARE, jobs)
    assert (p.claimed, p.picked_up, p.delivered, p.unclaimed, p.completed) == (
        claimed,
        picked,
        delivered,
        unclaimed,
        completed,
    )
    assert p.volunteers == sum(1 for j in jobs if j["state"] != "CANCELLED")


def test_rules_from_config():
    assert RULES.min_claim_plates == 10


@pytest.mark.parametrize(
    ("unclaimed", "plates", "ok"),
    [
        (150, 40, True),  # criterion 2
        (150, 150, True),
        (150, 10, True),
        (50, 5, False),  # criterion 3
        (50, 9, False),
        (8, 8, True),  # criterion 3: fewer than 10 left → all of them
        (8, 5, False),
        (8, 7, False),
        (10, 10, True),
        (150, 0, False),
        (150, -5, False),
    ],
)
def test_claim_limits(unclaimed, plates, ok):
    if ok:
        assert claim(unclaimed, plates, RULES) == plates
    else:
        with pytest.raises(ClaimError) as e:
            claim(unclaimed, plates, RULES)
        assert e.value.code == "VALIDATION_FAILED"


@pytest.mark.parametrize(("unclaimed", "plates"), [(0, 10), (30, 40), (8, 9)])
def test_claim_more_than_left_is_already_claimed(unclaimed, plates):
    with pytest.raises(ClaimError) as e:
        claim(unclaimed, plates, RULES)
    assert e.value.code == "PLATES_ALREADY_CLAIMED"


# --- Re-alert wait (D89: every 5 min, or 15 % of time left if shorter) ------------------

from datetime import UTC, datetime, timedelta  # noqa: E402

from annasetu.domain.jobs import realert_wait  # noqa: E402

T0 = datetime(2026, 12, 18, 12, 0, tzinfo=UTC)


@pytest.mark.parametrize(
    ("left", "wait"),
    [
        (timedelta(hours=5), timedelta(minutes=5)),
        (timedelta(minutes=20), timedelta(minutes=3)),  # 15 % of 20 min
        (timedelta(minutes=2), timedelta(minutes=1)),  # floor
        (timedelta(minutes=-30), timedelta(minutes=1)),  # already Expired: floor, never 0
    ],
)
def test_realert_wait(left, wait):
    assert realert_wait(T0, T0 + left, RULES) == wait
