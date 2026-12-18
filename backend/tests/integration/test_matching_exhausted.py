"""No Site left: the Donor keeps trying or discards (matching-offers ticket 06; criterion 13)."""

from datetime import timedelta

import pytest

from annasetu.domain.audit import Actor
from annasetu.domain.permissions import Membership
from annasetu.services.errors import ServiceError
from annasetu.services.matching import decide_remainder, start_matching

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


def choose(world, action, reason=None, who=DONOR, clock=None):
    ports = world.ports()
    if clock is not None:
        from dataclasses import replace

        ports = replace(ports, clock=clock)
    return decide_remainder(
        ports,
        world.LISTING,
        **who,
        action=action,
        reason=reason,
        now=world.NOW + timedelta(minutes=2),
    )


@pytest.fixture
def exhausted(world):
    """The only Site is 15 km away: outside the 10 km start radius."""
    world.site("FAR", 200, km=15)
    world.listing(100)
    assert start_matching(world.ports(), world.LISTING, now=world.NOW) == "EXHAUSTED"
    return world


def test_empty_round_tells_the_donor(exhausted, events):
    types = [e["type"] for e in events()]
    assert "MatchingExhausted" in types
    m = exhausted.meta()["matching"]
    assert (m["status"], m["unplacedPlates"], m["remainderAction"]) == (
        "EXHAUSTED",
        100,
        "DONOR_DECIDES",
    )


def test_keep_trying_widens_the_radius(exhausted, audit_log):
    out = choose(exhausted, "KEEP_TRYING")
    assert out["outcome"] == "OFFERED"
    (share,) = exhausted.shares()
    assert share["siteId"] == "FAR" and share["platesOffered"] == 100
    assert "KEEP_TRYING" in {a["action"] for a in audit_log()}


def test_keep_trying_skips_sites_that_said_no_and_asks_again(world):
    world.site("NO", 200, km=15)
    world.listing(100, excludedSiteIds=["NO"])
    start_matching(world.ports(), world.LISTING, now=world.NOW)
    assert choose(world, "KEEP_TRYING")["outcome"] == "EXHAUSTED"
    assert world.shares() == []
    assert world.meta()["matching"]["status"] == "EXHAUSTED"  # asked again


def test_discard_needs_a_reason(exhausted):
    with pytest.raises(ServiceError) as e:
        choose(exhausted, "DISCARD", reason="  ")
    assert e.value.code == "REASON_REQUIRED"


def test_discard_moves_plates_to_discarded_and_closes(exhausted, events, audit_log):
    clock = FakeClock()
    out = choose(exhausted, "DISCARD", reason="No time left", clock=clock)
    assert (out["discardedPlates"], out["state"]) == (100, "CLOSED")
    meta = exhausted.meta()
    assert meta["discardedPlates"] == 100 and meta["state"] == "CLOSED" and meta["closedAt"]
    assert clock.cancelled == [exhausted.LISTING]  # food-safety 04: no more clock alerts
    assert "RemainderDiscarded" in [e["type"] for e in events()]
    entry = next(a for a in audit_log() if a["action"] == "PLATES_DISCARDED")
    assert entry["reason"] == "No time left"


def test_discard_after_some_plates_accepted_matches_the_listing(world):
    from annasetu.services.matching import accept_share

    world.site("S1", 60, km=1)
    world.listing(100)
    start_matching(world.ports(), world.LISTING, now=world.NOW)  # 60 offered, 40 left
    (share,) = world.shares()
    accept_share(
        world.ports(),
        share["shareId"],
        user_id="u-S1",
        membership=Membership("SITE_INCHARGE", "S1", "ACTIVE"),
        actor=Actor("u-S1", "SITE_INCHARGE:S1"),
        decision=None,
        reason=None,
        plates=None,
        now=world.NOW + timedelta(minutes=1),
    )
    assert world.meta()["matching"]["status"] == "EXHAUSTED"
    out = choose(world, "DISCARD", reason="Rest is spoiling")
    assert (out["discardedPlates"], out["state"]) == (40, "MATCHED")


def test_choice_only_when_plates_wait(world):
    world.site("S1", 200, km=1)
    world.listing(100)
    start_matching(world.ports(), world.LISTING, now=world.NOW)
    with pytest.raises(ServiceError) as e:
        choose(world, "DISCARD", reason="x")
    assert e.value.code == "INVALID_TRANSITION"


def test_only_the_listings_donor_chooses(exhausted):
    other = {**DONOR, "membership": Membership("DONOR", "d2", "ACTIVE")}
    with pytest.raises(ServiceError) as e:
        choose(exhausted, "KEEP_TRYING", who=other)
    assert e.value.status == 403


def test_unknown_action_is_validation(exhausted):
    with pytest.raises(ServiceError) as e:
        choose(exhausted, "PANIC")
    assert e.value.code == "VALIDATION_FAILED"
