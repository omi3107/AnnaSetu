"""Delivery and Site Outcome rules (jobs-tracking 08, 09; D46, D53, D89)."""

from datetime import UTC, datetime, timedelta

import pytest

from annasetu.config.loader import load_config
from annasetu.domain.jobs import (
    JobRules,
    OutcomeError,
    outcome_reminder_times,
    site_outcome,
)

RULES = JobRules.from_config(load_config("job_rules_v1"))


def test_rules_hold_reminder_defaults():
    assert RULES.handover_remind_after == timedelta(minutes=10)  # D89
    assert RULES.outcome_reminder_hour == 9


def test_served_counts_all_plates():
    o = site_outcome({"outcome": "SERVED"}, plates=40)
    assert (o.outcome, o.plates_served, o.plates_discarded, o.reason) == ("SERVED", 40, 0, None)


def test_partly_served_needs_plates_and_reason():
    o = site_outcome({"outcome": "PARTLY_SERVED", "platesServed": 30, "reason": " Too much "}, 40)
    assert (o.plates_served, o.plates_discarded, o.reason) == (30, 10, "Too much")
    with pytest.raises(OutcomeError) as e:
        site_outcome({"outcome": "PARTLY_SERVED", "platesServed": 40, "reason": "x"}, 40)
    assert e.value.field == "platesServed"
    with pytest.raises(OutcomeError) as e:
        site_outcome({"outcome": "PARTLY_SERVED", "platesServed": 10}, 40)
    assert e.value.code == "REASON_REQUIRED"


def test_discarded_needs_reason_and_serves_nothing():
    o = site_outcome({"outcome": "DISCARDED", "reason": "Spoilt overnight"}, 40)
    assert (o.plates_served, o.plates_discarded) == (0, 40)
    with pytest.raises(OutcomeError) as e:
        site_outcome({"outcome": "DISCARDED", "reason": "  "}, 40)
    assert e.value.code == "REASON_REQUIRED"


@pytest.mark.parametrize("bad", [None, "EATEN", 1])
def test_unknown_outcome_is_rejected(bad):
    with pytest.raises(OutcomeError) as e:
        site_outcome({"outcome": bad}, 40)
    assert e.value.field == "outcome"


def test_outcome_reminders_at_safe_until_and_9_ist_next_day():
    delivered = datetime(2026, 12, 18, 14, 0, tzinfo=UTC)  # 19:30 IST
    safe_until = datetime(2026, 12, 18, 16, 0, tzinfo=UTC)
    times = outcome_reminder_times(delivered, safe_until, RULES)
    assert times == [safe_until, datetime(2026, 12, 19, 3, 30, tzinfo=UTC)]  # 09:00 IST


def test_outcome_reminder_skips_safe_until_already_passed():
    delivered = datetime(2026, 12, 18, 19, 0, tzinfo=UTC)  # 00:30 IST on 19 Dec
    safe_until = datetime(2026, 12, 18, 18, 0, tzinfo=UTC)
    # Next day in India is 20 Dec: the 09:00 reminder comes a day later, not 3 h later.
    assert outcome_reminder_times(delivered, safe_until, RULES) == [
        datetime(2026, 12, 20, 3, 30, tzinfo=UTC)
    ]
