"""Travel adapter: one matrix call per round, 10 min cache, straight-line fallback (ticket 03)."""

from datetime import UTC, datetime, timedelta

import pytest

from annasetu.adapters.travel import (
    FakeTravel,
    Fallback,
    LocationTravel,
    straight_line_km,
)
from annasetu.config.loader import load_config
from annasetu.domain.matching import TravelLeg

FALLBACK = Fallback.from_rules_data(load_config("match_rules_v1").data)
PICKUP = (28.6315, 77.2167)  # Connaught Place
SITES = {"A": (28.6731, 77.2894), "B": (28.5677, 77.2433)}


class FakeRoutes:
    def __init__(self, *, fail=False, cells=None):
        self.calls, self.fail, self.cells = [], fail, cells

    def calculate_route_matrix(self, **kwargs):
        self.calls.append(kwargs)
        if self.fail:
            raise RuntimeError("Location down")
        n = len(kwargs["Destinations"])
        cells = self.cells or [{"Distance": 5200 + i, "Duration": 1190} for i in range(n)]
        return {"RouteMatrix": [cells], "ErrorCount": 0}


class Clock:
    def __init__(self):
        self.t = datetime(2026, 12, 18, 12, 0, tzinfo=UTC)

    def __call__(self):
        return self.t


def adapter(client, clock=None):
    return LocationTravel(client, FALLBACK, cache_ttl=timedelta(minutes=10), now=clock or Clock())


def test_one_matrix_call_returns_minutes_per_site_and_vehicle():
    client = FakeRoutes()
    result = adapter(client).legs("L1", PICKUP, SITES, vehicle="SCOOTER")
    assert result.legs == {"A": TravelLeg(5.2, 20), "B": TravelLeg(5.2, 20)}
    assert not result.estimated
    (call,) = client.calls
    assert call["TravelMode"] == "Scooter"
    assert call["Origins"] == [{"Position": [77.2167, 28.6315]}]  # [lng, lat]
    assert [d["Position"] for d in call["Destinations"]] == [[77.2894, 28.6731], [77.2433, 28.5677]]


def test_car_is_the_default_vehicle():
    client = FakeRoutes()
    adapter(client).legs("L1", PICKUP, SITES)
    assert client.calls[0]["TravelMode"] == "Car"


def test_cache_hit_within_10_min_makes_no_new_call():
    client, clock = FakeRoutes(), Clock()
    travel = adapter(client, clock)
    travel.legs("L1", PICKUP, SITES)
    clock.t += timedelta(minutes=9)
    again = travel.legs("L1", PICKUP, {"A": SITES["A"]})  # a replan with fewer Sites
    assert len(client.calls) == 1
    assert set(again.legs) == {"A"}


@pytest.mark.parametrize(
    ("minutes", "listing", "sites", "vehicle"),
    [
        (10, "L1", SITES, "CAR"),  # expired
        (1, "L2", SITES, "CAR"),  # another Listing
        (1, "L1", {**SITES, "C": (28.70, 77.10)}, "CAR"),  # a new Site
        (1, "L1", SITES, "SCOOTER"),  # another vehicle
    ],
)
def test_cache_miss(minutes, listing, sites, vehicle):
    client, clock = FakeRoutes(), Clock()
    travel = adapter(client, clock)
    travel.legs("L1", PICKUP, SITES)
    clock.t += timedelta(minutes=minutes)
    travel.legs(listing, PICKUP, sites, vehicle=vehicle)
    assert len(client.calls) == 2


def test_service_failure_falls_back_to_straight_line_with_reason():
    result = adapter(FakeRoutes(fail=True)).legs("L1", PICKUP, SITES)
    assert result.estimated and result.estimated_site_ids == {"A", "B"}
    km = straight_line_km(PICKUP, SITES["A"]) * 1.4
    assert result.legs["A"].distance_km == round(km, 2)
    assert result.legs["A"].minutes == -(-km * 3 // 1)  # 20 km/h → 3 min per km, rounded up


def test_failed_round_is_not_cached():
    client = FakeRoutes(fail=True)
    travel = adapter(client)
    travel.legs("L1", PICKUP, SITES)
    travel.legs("L1", PICKUP, SITES)
    assert len(client.calls) == 2


def test_a_cell_without_route_is_estimated_alone():
    cells = [{"Distance": 5000, "Duration": 600}, {"Error": "OutOfBounds"}]
    result = adapter(FakeRoutes(cells=cells)).legs("L1", PICKUP, SITES)
    assert result.legs["A"] == TravelLeg(5.0, 10)
    assert result.estimated_site_ids == {"B"}


def test_no_sites_makes_no_call():
    client = FakeRoutes()
    assert adapter(client).legs("L1", PICKUP, {}).legs == {}
    assert client.calls == []


def test_fake_travel_is_straight_line_and_marked_estimated():
    result = FakeTravel(FALLBACK).legs("L1", PICKUP, SITES)
    assert result.estimated_site_ids == {"A", "B"}
    assert 5 < result.legs["A"].distance_km < 15
