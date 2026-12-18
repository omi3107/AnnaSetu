"""Spoilage Clock alert plan: 50 % left, 15 min left, passed (D85, D90, criterion 14)."""

from datetime import UTC, datetime, timedelta

from annasetu.domain.clock import plan_clock_alerts, schedule_name

T0 = datetime(2026, 12, 19, 13, 0, tzinfo=UTC)


def plan(confirmed_min, safe_until_min, now_min):
    return [
        (a.kind, int((a.at - T0).total_seconds() // 60))
        for a in plan_clock_alerts(
            confirmed_at=T0 + timedelta(minutes=confirmed_min),
            safe_until=T0 + timedelta(minutes=safe_until_min),
            now=T0 + timedelta(minutes=now_min),
        )
    ]


def test_three_alerts_for_a_fresh_listing():
    assert plan(0, 240, 0) == [("CLOCK_50", 120), ("CLOCK_15", 225), ("CLOCK_PASSED", 240)]


def test_past_alerts_are_skipped():
    assert plan(0, 240, 130) == [("CLOCK_15", 225), ("CLOCK_PASSED", 240)]


def test_confirmed_with_less_than_15_min_left_schedules_only_passed():
    assert plan(0, 10, 0) == [("CLOCK_PASSED", 10)]


def test_half_alert_dropped_when_it_would_come_after_the_15_min_alert():
    assert plan(0, 20, 0) == [("CLOCK_15", 5), ("CLOCK_PASSED", 20)]


def test_already_expired_gets_no_alerts():
    assert plan(0, 60, 60) == []


def test_reschedule_keeps_the_confirm_time_as_start():
    assert plan(0, 120, 30) == [("CLOCK_50", 60), ("CLOCK_15", 105), ("CLOCK_PASSED", 120)]


def test_schedule_names_are_deterministic_and_valid():
    name = schedule_name("01JABCDEFGHJKMNPQRSTVWXYZ0", "CLOCK_PASSED")
    assert name == "clock-01JABCDEFGHJKMNPQRSTVWXYZ0-CLOCK_PASSED"
    assert len(name) <= 64
