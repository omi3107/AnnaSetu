"""Reject, timeout, reminder, partial accept and cancel → replan (matching-offers ticket 05;
criteria 9, 11, 12)."""

from datetime import datetime, timedelta

import pytest

from annasetu.domain.audit import Actor
from annasetu.domain.decision import DecisionError
from annasetu.domain.permissions import Membership
from annasetu.services.errors import ServiceError
from annasetu.services.matching import (
    accept_share,
    cancel_share,
    dish_fractions,
    expire_overdue_offers,
    handle_offer_timer,
    reject_share,
    start_matching,
)


def who(site_id):
    return {
        "user_id": f"u-{site_id}",
        "membership": Membership("SITE_INCHARGE", site_id, "ACTIVE"),
        "actor": Actor(f"u-{site_id}", f"SITE_INCHARGE:{site_id}"),
    }


def by_site(world, state=None):
    return {s["siteId"]: s for s in world.shares() if state is None or s["state"] == state}


def later(world, minutes=1):
    return world.NOW + timedelta(minutes=minutes)


def reject(world, site_id, reason="Kitchen full", at=None):
    share = by_site(world, "OFFERED")[site_id]
    return reject_share(
        world.ports(), share["shareId"], **who(site_id), reason=reason, now=at or later(world)
    )


def accept(world, site_id, plates=None, at=None):
    share = by_site(world, "OFFERED")[site_id]
    return accept_share(
        world.ports(),
        share["shareId"],
        **who(site_id),
        decision=None,
        reason=None,
        plates=plates,
        now=at or later(world),
    )


def timer(world, share, kind, at):
    payload = {
        "shareId": share["shareId"],
        "listingId": world.LISTING,
        "kind": kind,
        "replyBy": share["replyBy"],
    }
    return handle_offer_timer(world.ports(), payload, now=at)


@pytest.fixture
def two_sites(world):
    """100 Plates: S1 (Need 100) gets them all; S2 (Need 90) is next in line."""
    world.site("S1", 100, km=1)
    world.site("S2", 90, km=2)
    world.listing(100)
    start_matching(world.ports(), world.LISTING, now=world.NOW)
    assert list(by_site(world)) == ["S1"]
    return world


# --- reminder and timeout (criterion 9) -------------------------------------------------


def test_one_reminder_at_half_the_window(two_sites, events, audit_log):
    share = by_site(two_sites)["S1"]
    events()
    assert timer(two_sites, share, "REMIND", later(two_sites, 5)) == "REMINDED"
    assert timer(two_sites, by_site(two_sites)["S1"], "REMIND", later(two_sites, 5)) == (
        "SKIPPED_DUPLICATE"
    )
    assert [e["type"] for e in events()] == ["OfferReminder"]
    assert "OFFER_REMINDER" in {a["action"] for a in audit_log()}


def test_timeout_replans_to_another_site(two_sites, events):
    share = by_site(two_sites)["S1"]
    assert timer(two_sites, share, "TIMEOUT", later(two_sites, 10)) == "TIMED_OUT"
    shares = by_site(two_sites)
    assert shares["S1"]["state"] == "TIMED_OUT"
    assert shares["S2"]["state"] == "OFFERED" and shares["S2"]["platesOffered"] == 90
    assert shares["S2"]["parentShareId"] == share["shareId"]
    assert "S1" in two_sites.meta()["excludedSiteIds"]
    assert "ShareTimedOut" in [e["type"] for e in events()]


def test_lost_timeout_is_recovered_when_the_inbox_loads(two_sites, events):
    """ADR 0004 risk: a lost TIMEOUT schedule must not leave a Share Offered for ever."""
    share = by_site(two_sites)["S1"]
    grace = two_sites.ports().rules.lost_timer_grace
    reply_by = datetime.fromisoformat(share["replyBy"])
    assert expire_overdue_offers(two_sites.ports(), "S1", now=reply_by + grace / 2) == []
    assert by_site(two_sites)["S1"]["state"] == "OFFERED"
    expired = expire_overdue_offers(two_sites.ports(), "S1", now=reply_by + grace)
    assert expired == [share["shareId"]]
    shares = by_site(two_sites)
    assert shares["S1"]["state"] == "TIMED_OUT"
    assert shares["S2"]["state"] == "OFFERED"
    assert "ShareTimedOut" in [e["type"] for e in events()]


def test_recovery_ignores_decided_shares(two_sites):
    accept(two_sites, "S1")
    assert expire_overdue_offers(two_sites.ports(), "S1", now=later(two_sites, 60)) == []


def test_timer_after_a_decision_does_nothing(two_sites):
    share = by_site(two_sites)["S1"]
    accept(two_sites, "S1")
    assert timer(two_sites, share, "TIMEOUT", later(two_sites, 10)) == "SKIPPED_DECIDED"
    assert timer(two_sites, share, "REMIND", later(two_sites, 5)) == "SKIPPED_DECIDED"


def test_decisions_cancel_the_timers(two_sites):
    share = by_site(two_sites)["S1"]
    assert share["shareId"] in two_sites.offers.active
    reject(two_sites, "S1")
    assert share["shareId"] in two_sites.offers.cancelled
    assert by_site(two_sites)["S2"]["shareId"] in two_sites.offers.active


# --- reject (criterion 12) ---------------------------------------------------------------


def test_reject_needs_a_reason(two_sites):
    with pytest.raises(DecisionError) as e:
        reject(two_sites, "S1", reason=" ")
    assert e.value.code == "REASON_REQUIRED"


def test_rejecting_site_is_never_offered_this_listing_again(two_sites, events, audit_log):
    out = reject(two_sites, "S1")
    assert out["replan"] == "OFFERED"
    shares = by_site(two_sites)
    assert shares["S1"]["state"] == "REJECTED" and shares["S1"]["reason"] == "Kitchen full"
    reject(two_sites, "S2")  # S2 says no too: only S1 is left in Delhi, and it said no
    assert set(by_site(two_sites, "OFFERED")) == set()
    assert two_sites.meta()["matching"]["status"] == "EXHAUSTED"
    types = [e["type"] for e in events()]
    assert {"ShareRejected", "DecisionMade", "MatchingExhausted"} <= set(types)
    assert {"SHARE_REJECTED", "DECISION_MADE"} <= {a["action"] for a in audit_log()}


def test_reject_after_decision_is_409(two_sites):
    accept(two_sites, "S1")
    share = by_site(two_sites)["S1"]
    with pytest.raises(ServiceError) as e:
        reject_share(
            two_sites.ports(), share["shareId"], **who("S1"), reason="x", now=later(two_sites)
        )
    assert e.value.code == "SHARE_NOT_OFFERED"


# --- partial accept (criterion 11) ---------------------------------------------------


def test_partial_accept_replans_the_rest(two_sites):
    accept(two_sites, "S1", plates=60)
    shares = by_site(two_sites)
    assert shares["S1"]["platesAccepted"] == 60
    assert shares["S2"]["platesOffered"] == 40 and not shares["S2"]["isTopUp"]


def test_small_remainder_becomes_a_top_up_to_an_accepting_site(world):
    world.site("S1", 60, km=1)
    world.site("S2", 60, km=2)
    world.listing(120)
    start_matching(world.ports(), world.LISTING, now=world.NOW)
    accept(world, "S1")
    accept(world, "S2", plates=50)  # 10 Plates left, under the 20 minimum
    top_up = [s for s in world.shares() if s.get("isTopUp")]
    assert [(s["siteId"], s["platesOffered"], s["state"]) for s in top_up] == [
        ("S1", 10, "OFFERED")
    ]


def test_top_up_waits_while_other_offers_are_pending(world):
    world.site("S1", 60, km=1)
    world.site("S2", 60, km=2)
    world.listing(120)
    start_matching(world.ports(), world.LISTING, now=world.NOW)
    accept(world, "S1", plates=50)  # 10 left, S2 still deciding
    assert not [s for s in world.shares() if s.get("isTopUp")]


def test_small_remainder_with_no_accepting_site_goes_to_the_donor(world):
    world.site("S1", 60, km=1)
    world.listing(70)
    start_matching(world.ports(), world.LISTING, now=world.NOW)  # 60 offered, 10 left
    accept(world, "S1")
    assert world.meta()["matching"]["status"] == "EXHAUSTED"
    assert world.meta()["matching"]["unplacedPlates"] == 10


def test_replan_scales_dishes_by_what_is_left():
    shares = [
        {
            "state": "ACCEPTED",
            "platesOffered": 100,
            "platesAccepted": 60,
            "dishes": [{"dishId": "rice", "ratio": 1.0}],
        },
        {"state": "REJECTED", "platesOffered": 40, "dishes": [{"dishId": "rice", "ratio": 0.4}]},
    ]
    assert dish_fractions(shares) == {"rice": 0.4}


# --- cancel after accept ---------------------------------------------------------------


def test_cancel_accepted_share_replans_its_plates(two_sites, events):
    accept(two_sites, "S1")
    share = by_site(two_sites)["S1"]
    out = cancel_share(
        two_sites.ports(),
        share["shareId"],
        **who("S1"),
        reason="Gas ran out",
        now=later(two_sites, 3),
    )
    assert out["replan"] == "OFFERED"
    shares = by_site(two_sites)
    assert shares["S1"]["state"] == "CANCELLED" and "gsi4pk" not in shares["S1"]
    assert shares["S2"]["state"] == "OFFERED"
    assert two_sites.meta()["state"] == "OPEN"
    assert "ShareCancelled" in [e["type"] for e in events()]


def test_cancel_needs_reason_and_an_unclaimed_accepted_share(two_sites):
    share = by_site(two_sites)["S1"]
    with pytest.raises(ServiceError) as e:
        cancel_share(
            two_sites.ports(), share["shareId"], **who("S1"), reason="", now=later(two_sites)
        )
    assert e.value.code == "REASON_REQUIRED"
    with pytest.raises(ServiceError) as e:
        cancel_share(
            two_sites.ports(), share["shareId"], **who("S1"), reason="x", now=later(two_sites)
        )
    assert e.value.code == "INVALID_TRANSITION"  # still Offered
    accept(two_sites, "S1")
    two_sites.put({**by_site(two_sites)["S1"], "platesUnclaimed": 50})  # a Volunteer claimed
    with pytest.raises(ServiceError) as e:
        cancel_share(
            two_sites.ports(), share["shareId"], **who("S1"), reason="x", now=later(two_sites)
        )
    assert e.value.code == "INVALID_TRANSITION"
