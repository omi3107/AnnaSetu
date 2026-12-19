"""Headcount reminders (site-ops 04; D90, D92; criterion 7)."""

from datetime import datetime, timedelta

import pytest

from annasetu.domain.meal_service import IST
from annasetu.handlers.rest import sites as sites_rest
from annasetu.handlers.scheduler import site_timer
from annasetu.services.sites import (
    HEADCOUNT_REMINDER,
    PLAN_REMINDERS,
    handle_site_timer,
    reminder_name,
)

KITCHEN = [
    {"mealServiceId": "ms-lunch", "name": "Lunch", "start": "12:00", "end": "15:00"},
    {"mealServiceId": "ms-dinner", "name": "Dinner", "start": "19:00", "end": "22:00"},
]


class FakeTimers:
    def __init__(self):
        self.active = {}

    def schedule(self, name, at, payload):
        self.active[name] = (at, payload)

    def cancel(self, name):
        self.active.pop(name, None)


@pytest.fixture
def timers():
    return FakeTimers()


def at(hh, mm=0):
    return datetime(2026, 12, 18, hh, mm, tzinfo=IST)


def run(timers, payload, now):
    return handle_site_timer(sites_rest.ports(), timers, payload, now=now)


def test_daily_plan_schedules_two_hours_before_each_meal_service(rest_env, world, timers):
    world.site("S1", 80)  # Dinner 19:00–01:00
    world.site("S2", headcount=None, mealServices=KITCHEN)
    world.site("S3", headcount=None, active=False)
    out = run(timers, {"kind": PLAN_REMINDERS}, at(0, 5))
    assert out == "PLANNED 3"
    when = {p["siteId"] + "/" + p["mealServiceId"]: t for t, p in timers.active.values()}
    assert when == {
        "S1/ms-dinner": at(17),
        "S2/ms-lunch": at(10),
        "S2/ms-dinner": at(17),
    }
    assert reminder_name("S2", "2026-12-18", "ms-lunch") in timers.active
    assert all(len(n) <= 64 for n in timers.active)


def test_plan_skips_reminders_already_past(rest_env, world, timers):
    world.site("S2", headcount=None, mealServices=KITCHEN)
    assert run(timers, {"kind": PLAN_REMINDERS}, at(11)) == "PLANNED 1"  # Lunch's 10:00 passed


def payload(site="S1", ms="ms-dinner"):
    return {"kind": HEADCOUNT_REMINDER, "siteId": site, "date": "2026-12-18", "mealServiceId": ms}


def test_missing_headcount_sends_one_in_app_reminder(rest_env, world, timers, drain, domain_bus):
    world.site("S1", headcount=None)
    drain(domain_bus["capture_url"])
    assert run(timers, payload(), at(17)) == "REMINDED"
    assert run(timers, payload(), at(17, 1)) == "DUPLICATE"  # a repeated timer: still one
    (event,) = drain(domain_bus["capture_url"])
    assert event["detail-type"] == "HeadcountMissing"
    data = event["detail"]["data"]
    assert data["mealServiceName"] == "Dinner" and data["startsAt"] == "2026-12-18T13:30:00.000Z"


def test_no_reminder_when_headcount_is_set(rest_env, world, timers, drain, domain_bus):
    world.site("S1", 80)
    drain(domain_bus["capture_url"])
    assert run(timers, payload(), at(17)) == "SET"
    assert drain(domain_bus["capture_url"]) == []


def test_zero_headcount_counts_as_set(rest_env, world, timers):
    world.site("S1", headcount=0)  # D101: 0 is a real value
    assert run(timers, payload(), at(17)) == "SET"


def test_reminder_marker_does_not_look_like_a_headcount(rest_env, world, timers):
    world.site("S1", headcount=None)
    run(timers, payload(), at(17))
    rows = world.ports().store.headcounts("S1", "2026-12-17")
    assert all(r["sk"].startswith("HC#") for r in rows)


def test_removed_meal_service_or_site_is_skipped(rest_env, world, timers):
    world.site("S1", headcount=None)
    assert run(timers, payload(ms="ms-gone"), at(17)) == "SKIPPED"
    assert run(timers, payload(site="S404"), at(17)) == "SKIPPED"


def test_lambda_entry_point(rest_env, world, monkeypatch):
    world.site("S1", headcount=None)
    monkeypatch.setattr(site_timer, "utc_now", lambda: at(17) + timedelta(seconds=1))
    assert site_timer.handler(payload(), None) == {"outcome": "REMINDED"}
