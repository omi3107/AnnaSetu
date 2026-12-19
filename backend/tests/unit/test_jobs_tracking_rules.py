"""Live Tracking rules (jobs-tracking 04; criteria 8, 9; D27, D87, D89)."""

from datetime import UTC, datetime, timedelta

import pytest

from annasetu.config.loader import load_config
from annasetu.domain.jobs import (
    DELIVERY_LEG,
    PICKUP_LEG,
    JobRules,
    arrival_caution,
    arrival_due,
    may_watch,
    tracking_leg,
)

RULES = JobRules.from_config(load_config("job_rules_v1"))
T0 = datetime(2026, 12, 18, 12, 0, tzinfo=UTC)
STARTED = {"tripStartedAt": "2026-12-18T11:50:00.000Z"}


@pytest.mark.parametrize(
    ("job", "leg"),
    [
        ({"state": "ASSIGNED"}, None),  # criterion 8: before Start trip
        ({"state": "ASSIGNED", **STARTED}, PICKUP_LEG),
        ({"state": "PICKED_UP", **STARTED}, DELIVERY_LEG),
        ({"state": "PICKED_UP"}, DELIVERY_LEG),  # picked up without tapping Start: still tracked
        ({"state": "HANDED_OVER", **STARTED}, None),  # criterion 8: stops at Hand-over
        ({"state": "DELIVERED", **STARTED}, None),
        ({"state": "CANCELLED", **STARTED}, None),
        ({"state": "DISCARDED", **STARTED}, None),
    ],
)
def test_tracking_leg(job, leg):
    assert tracking_leg(job) == leg


@pytest.mark.parametrize(
    ("role", "leg", "ok"),
    [
        ("DONOR", PICKUP_LEG, True),  # criterion 9
        ("DONOR", DELIVERY_LEG, False),
        ("SITE_INCHARGE", PICKUP_LEG, False),
        ("SITE_INCHARGE", DELIVERY_LEG, True),
        ("ORG_ADMIN", PICKUP_LEG, True),
        ("ORG_ADMIN", DELIVERY_LEG, True),
        ("PLATFORM_ADMIN", DELIVERY_LEG, True),
        ("VOLUNTEER", PICKUP_LEG, True),  # own Job only, checked by `authorize`
        ("DONOR", None, False),
        ("PLATFORM_ADMIN", None, False),
    ],
)
def test_may_watch(role, leg, ok):
    assert may_watch(role, leg) is ok


@pytest.mark.parametrize(
    ("last", "due"),
    [(None, True), (T0 - timedelta(minutes=1), False), (T0 - timedelta(minutes=2), True)],
)
def test_arrival_recompute_at_most_every_2_min(last, due):
    assert arrival_due(last, T0, RULES) is due


@pytest.mark.parametrize(
    ("expected", "caution"),
    [
        (timedelta(minutes=-31), False),
        (timedelta(minutes=-30), False),
        (timedelta(minutes=-29), True),
    ],
)
def test_arrival_caution_after_safe_until_minus_buffer(expected, caution):
    safe_until = T0 + timedelta(hours=1)
    buffer = timedelta(minutes=30)
    assert arrival_caution(safe_until + expected, safe_until, buffer) is caution


# --- Pickup Checklist (D89; criterion 10) ----------------------------------------------

from annasetu.domain.jobs import CHECKLIST_ITEMS, ChecklistError, evaluate_checklist  # noqa: E402

ALL_YES = dict.fromkeys(CHECKLIST_ITEMS, True)


def test_checklist_items_match_d89():
    assert CHECKLIST_ITEMS == ("looksOk", "smellsOk", "containersClean", "dietsApart", "fssaiLabel")


def test_all_yes_has_no_reasons():
    assert evaluate_checklist(ALL_YES) == []


@pytest.mark.parametrize("item", CHECKLIST_ITEMS)
def test_each_no_adds_its_reason(item):
    [reason] = evaluate_checklist({**ALL_YES, item: False})
    assert reason.code == "PICKUP_CHECK_FAILED" and reason.params == {"item": item}


def test_two_nos_two_reasons_in_order():
    out = evaluate_checklist({**ALL_YES, "smellsOk": False, "looksOk": False})
    assert [r.params["item"] for r in out] == ["looksOk", "smellsOk"]


@pytest.mark.parametrize("bad", [{}, {**ALL_YES, "looksOk": None}, {**ALL_YES, "looksOk": "yes"}])
def test_every_item_needs_a_yes_or_no(bad):
    with pytest.raises(ChecklistError):
        evaluate_checklist(bad)
