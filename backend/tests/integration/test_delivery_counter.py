"""Delivery counter: `JobDelivered` → Plates received (site-ops 03; criteria 1, 2, 3, 11)."""

from datetime import datetime

import pytest

from annasetu.domain.meal_service import IST
from annasetu.handlers.events import delivery_counter
from annasetu.services.jobs import _meal_service_slot

KITCHEN = [
    {"mealServiceId": "ms-lunch", "name": "Lunch", "start": "12:00", "end": "15:00"},
    {"mealServiceId": "ms-dinner", "name": "Dinner", "start": "19:00", "end": "22:00"},
]


@pytest.fixture
def deliver(rest_env, world):
    def _deliver(site_id, at, plates, *, event_id="e1", job_id="J1", site=None):
        slot = _meal_service_slot(site or world.ports().store.entity(site_id), at)
        detail = {
            "eventId": event_id,
            "type": "JobDelivered",
            "entityId": job_id,
            "listingId": "L1",
            "data": {"siteId": site_id, "orgId": "O1", "plates": plates, **slot},
        }
        return delivery_counter.handler({"detail": detail}, None)

    return _deliver


def record(world, site_id, day, ms):
    return world.ports().store.get({"pk": f"SITE#{site_id}", "sk": f"HC#{day}#{ms}"})


def test_after_midnight_delivery_counts_for_last_nights_dinner(world, deliver):
    world.site("S1", headcount=80, received=0)  # Dinner 19:00–01:00
    out = deliver("S1", datetime(2026, 12, 19, 0, 30, tzinfo=IST), 30)  # criterion 1
    assert out == {"outcome": "COUNTED"}
    hc = record(world, "S1", "2026-12-18", "ms-dinner")
    assert hc["platesReceived"] == 30 and hc["headcount"] == 80  # Need 50 (criterion 3)


def test_between_meals_delivery_counts_for_the_next_one(world, deliver):
    world.site("S2", headcount=None, mealServices=KITCHEN)
    deliver("S2", datetime(2026, 12, 18, 16, 30, tzinfo=IST), 25)  # criterion 2
    hc = record(world, "S2", "2026-12-18", "ms-dinner")
    assert hc["platesReceived"] == 25 and hc["estimated"] is True and "headcount" not in hc
    assert record(world, "S2", "2026-12-18", "ms-lunch") is None


def test_same_event_twice_counts_once(world, deliver):
    world.site("S1", headcount=80)
    at = datetime(2026, 12, 18, 20, 0, tzinfo=IST)
    deliver("S1", at, 30)
    assert deliver("S1", at, 30) is None  # criterion 11: skipped by event id
    # a replay with a new event id for the same Job is still counted once
    assert deliver("S1", at, 30, event_id="e2") == {"outcome": "DUPLICATE"}
    deliver("S1", at, 20, event_id="e3", job_id="J2")
    assert record(world, "S1", "2026-12-18", "ms-dinner")["platesReceived"] == 50


def test_over_delivery_keeps_counting_and_need_shows_zero(world, deliver):
    from annasetu.domain.permissions import Membership
    from annasetu.handlers.rest import sites as sites_rest
    from annasetu.services.sites import get_site

    world.site("S1", headcount=40)
    deliver("S1", datetime(2026, 12, 18, 20, 0, tzinfo=IST), 60)
    assert record(world, "S1", "2026-12-18", "ms-dinner")["platesReceived"] == 60  # Impact
    view = get_site(
        sites_rest.ports(),
        "S1",
        user_id="u-s1",
        membership=Membership("SITE_INCHARGE", "S1", "ACTIVE"),
        now=datetime(2026, 12, 18, 20, 5, tzinfo=IST),
    )
    assert view["today"][0]["need"] == 0


def test_site_without_meal_services_is_skipped(world, deliver):
    world.site("S3", mealServices=[], headcount=None)
    assert deliver("S3", datetime(2026, 12, 18, 20, 0, tzinfo=IST), 10) == {"outcome": "SKIPPED"}
