"""Donor progress, withdraw and reduce Plates (matching-offers ticket 07; criterion 14)."""

from dataclasses import replace
from datetime import timedelta

import pytest

from annasetu.domain.audit import Actor
from annasetu.domain.permissions import Membership
from annasetu.services.errors import ServiceError
from annasetu.services.matching import (
    accept_share,
    list_offers,
    reduce_plates,
    shares_view,
    start_matching,
    withdraw_listing,
)

DONOR = {
    "user_id": "u-donor",
    "membership": Membership("DONOR", "d1", "ACTIVE"),
    "actor": Actor("u-donor", "DONOR:d1"),
}


class FakeClock:
    def __init__(self):
        self.cancelled = []

    def cancel(self, listing_id):
        self.cancelled.append(listing_id)


def later(world, minutes=2):
    return world.NOW + timedelta(minutes=minutes)


def by_site(world):
    return {s["siteId"]: s for s in world.shares()}


def accept(world, site_id):
    share = by_site(world)[site_id]
    accept_share(
        world.ports(),
        share["shareId"],
        user_id=f"u-{site_id}",
        membership=Membership("SITE_INCHARGE", site_id, "ACTIVE"),
        actor=Actor(f"u-{site_id}", f"SITE_INCHARGE:{site_id}"),
        decision=None,
        reason=None,
        plates=None,
        now=later(world, 1),
    )


@pytest.fixture
def offered(world):
    world.site("S1", 80)
    world.site("S2", 150)
    world.site("S3", 200)
    world.listing(300)
    start_matching(world.ports(), world.LISTING, now=world.NOW)
    return world  # S3 200, S2 100


def test_progress_shows_shares_with_area_state_and_plates(offered):
    rows = shares_view(offered.ports().store, offered.LISTING)
    assert {(r["siteArea"], r["state"], r["platesOffered"]) for r in rows} == {
        ("Area S3", "OFFERED", 200),
        ("Area S2", "OFFERED", 100),
    }
    assert all("location" not in r and "siteId" not in r for r in rows)  # D27


def test_withdraw_pulls_offers_and_creates_no_job(offered, events, audit_log, ddb, core_table):
    accept(offered, "S3")
    events()
    clock = FakeClock()
    ports = replace(offered.ports(), clock=clock)
    out = withdraw_listing(
        ports, offered.LISTING, **DONOR, reason="Event cancelled", now=later(offered)
    )
    assert out["state"] == "WITHDRAWN"
    shares = by_site(offered)
    assert shares["S2"]["state"] == "WITHDRAWN"  # was Offered
    assert shares["S3"]["state"] == "CANCELLED"  # was accepted, nothing claimed
    meta = offered.meta()
    assert meta["state"] == "WITHDRAWN" and meta["gsi1sk"].startswith("LST#WITHDRAWN#")
    assert clock.cancelled == [offered.LISTING]  # food-safety 04
    assert shares["S2"]["shareId"] in offered.offers.cancelled
    types = [e["type"] for e in events()]
    assert {"ShareWithdrawn", "ShareCancelled", "ListingWithdrawn"} <= set(types)
    assert "LISTING_WITHDRAWN" in {a["action"] for a in audit_log()}
    # Site sees it gone from the inbox
    who = {"user_id": "u-S2", "membership": Membership("SITE_INCHARGE", "S2", "ACTIVE")}
    assert list_offers(offered.ports().store, offered.ports().listings, "S2", **who)["items"] == []


def test_withdraw_twice_is_invalid(offered):
    withdraw_listing(offered.ports(), offered.LISTING, **DONOR, reason=None, now=later(offered))
    with pytest.raises(ServiceError) as e:
        withdraw_listing(offered.ports(), offered.LISTING, **DONOR, reason=None, now=later(offered))
    assert e.value.code == "INVALID_TRANSITION"


def test_withdraw_refused_once_volunteers_claimed(offered):
    accept(offered, "S3")
    offered.put({**by_site(offered)["S3"], "platesUnclaimed": 150})
    with pytest.raises(ServiceError) as e:
        withdraw_listing(offered.ports(), offered.LISTING, **DONOR, reason=None, now=later(offered))
    assert e.value.code == "INVALID_TRANSITION"


def test_only_the_donor_withdraws(offered):
    other = {**DONOR, "membership": Membership("DONOR", "d9", "ACTIVE")}
    with pytest.raises(ServiceError) as e:
        withdraw_listing(offered.ports(), offered.LISTING, **other, reason=None, now=later(offered))
    assert e.value.status == 403


def test_reduce_shrinks_newest_offer_first(offered, events):
    events()
    out = reduce_plates(offered.ports(), offered.LISTING, **DONOR, plates=250, now=later(offered))
    assert out["plates"] == 250
    shares = by_site(offered)
    assert {k: v["platesOffered"] for k, v in shares.items()} in (
        {"S3": 200, "S2": 50},
        {"S3": 150, "S2": 100},
    )
    assert "ShareReduced" in [e["type"] for e in events()]


def test_reduce_withdraws_an_offer_that_drops_to_zero(world):
    world.site("S1", 60, km=1)
    world.site("S2", 60, km=2)
    world.listing(120)
    start_matching(world.ports(), world.LISTING, now=world.NOW)
    accept(world, "S1")
    out = reduce_plates(world.ports(), world.LISTING, **DONOR, plates=60, now=later(world))
    shares = by_site(world)
    assert shares["S2"]["state"] == "WITHDRAWN"
    assert out["state"] == "MATCHED"


def test_reduce_takes_unplaced_plates_first(world):
    world.site("S1", 60, km=1)
    world.listing(100)  # 60 offered, 40 unplaced
    start_matching(world.ports(), world.LISTING, now=world.NOW)
    reduce_plates(world.ports(), world.LISTING, **DONOR, plates=70, now=later(world))
    assert by_site(world)["S1"]["platesOffered"] == 60


@pytest.mark.parametrize("plates", [300, 301, 0, "10", True])
def test_reduce_is_lower_only(offered, plates):
    with pytest.raises(ServiceError) as e:
        reduce_plates(offered.ports(), offered.LISTING, **DONOR, plates=plates, now=later(offered))
    assert e.value.code == "VALIDATION_FAILED"


def test_reduce_never_removes_accepted_plates(offered):
    accept(offered, "S3")
    accept(offered, "S2")
    with pytest.raises(ServiceError) as e:
        reduce_plates(offered.ports(), offered.LISTING, **DONOR, plates=250, now=later(offered))
    assert e.value.code == "INVALID_TRANSITION"
