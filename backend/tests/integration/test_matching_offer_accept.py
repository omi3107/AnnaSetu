"""Offer a Share and accept it (matching-offers ticket 04; criteria 1, 10, 11, 15, 17)."""

from datetime import timedelta

import pytest

from annasetu.adapters.dynamo_codec import from_item, to_attr
from annasetu.domain.audit import Actor
from annasetu.domain.permissions import Membership
from annasetu.services.errors import ServiceError
from annasetu.services.matching import accept_share, list_offers, start_matching

NOW = None  # set from the world


@pytest.fixture
def audit_log(ddb, audit_table):
    def _read():
        items = ddb.scan(TableName=audit_table)["Items"]
        return [from_item(i) for i in items]

    return _read


@pytest.fixture
def events(drain, domain_bus):
    return lambda: [b["detail"] for b in drain(domain_bus["capture_url"])]


def incharge(site_id):
    return {"user_id": f"u-{site_id}", "membership": Membership("SITE_INCHARGE", site_id, "ACTIVE")}


def accept(world, share, plates=None, *, site_id=None, at=None, decision=None, reason=None):
    who = incharge(site_id or share["siteId"])
    return accept_share(
        world.ports(),
        share["shareId"],
        **who,
        actor=Actor(who["user_id"], f"SITE_INCHARGE:{who['membership'].scope_id}"),
        decision=decision,
        reason=reason,
        plates=plates,
        now=at or world.NOW + timedelta(minutes=1),
    )


@pytest.fixture
def offered(world):
    world.site("S1", 80)
    world.site("S2", 150)
    world.site("S3", 200)
    world.listing(300)
    assert start_matching(world.ports(), world.LISTING, now=world.NOW) == "OFFERED"
    return {s["siteId"]: s for s in world.shares()}


# --- planning round on ListingConfirmed ----------------------------------------------


def test_confirmed_listing_is_planned_into_offered_shares(world, offered, events, audit_log):
    assert {k: v["platesOffered"] for k, v in offered.items()} == {"S3": 200, "S2": 100}
    s3 = offered["S3"]
    assert s3["state"] == "OFFERED" and s3["matchRulesVersion"] == "match_rules_v1"
    assert s3["gsi2pk"] == "SITE#S3" and s3["gsi2sk"].startswith("SHARE#OFFERED#")
    assert set(s3["matchFactors"]) >= {"need", "margin", "travel"}
    # Reply Window: 15 % of 5 h is over 10 min → 10 min; reminder at half
    assert s3["replyBy"] == "2026-12-18T11:40:00.000Z"
    timers = world.offers.active[s3["shareId"]]
    assert timers["remindAt"] == world.NOW + timedelta(minutes=5)
    types = [e["type"] for e in events()]
    assert types.count("ShareOffered") == 2
    offers_logged = [a for a in audit_log() if a["action"] == "SHARE_OFFERED"]
    assert len(offers_logged) == 2  # criterion 17
    assert offers_logged[0]["snapshot"]["matchRulesVersion"] == "match_rules_v1"
    assert "matchFactors" in offers_logged[0]["snapshot"]
    assert world.meta()["matching"]["round"] == 1


def test_start_matching_twice_plans_once(world, offered):
    assert start_matching(world.ports(), world.LISTING, now=world.NOW) == "SKIPPED_STARTED"
    assert len(world.shares()) == 2


def test_listing_not_open_is_skipped(world):
    world.listing(state="DRAFT")
    assert start_matching(world.ports(), world.LISTING, now=world.NOW) == "SKIPPED_INACTIVE"


def test_unverified_org_sites_are_not_offered(world):
    world.org("O2", status="PENDING")
    world.site("S9", 200, org_id="O2")
    world.listing(100)
    assert start_matching(world.ports(), world.LISTING, now=world.NOW) == "EXHAUSTED"
    assert world.shares() == []


def test_scheduler_failure_keeps_the_offers(world):
    class Broken:
        def schedule(self, *a, **k):
            raise RuntimeError("Scheduler down")

    world.offers = Broken()
    world.site("S1", 80)
    world.listing(50)
    assert start_matching(world.ports(), world.LISTING, now=world.NOW) == "OFFERED"
    assert len(world.shares()) == 1


# --- inbox ------------------------------------------------------------------------------


def test_site_incharge_sees_offer_with_verdict_clock_and_match_reason(world, offered):
    out = list_offers(world.ports().store, world.ports().listings, "S3", **incharge("S3"))
    (offer,) = out["items"]
    assert offer["platesOffered"] == 200 and offer["verdict"] == "SAFE"
    assert offer["safeUntil"] and offer["replyBy"] and offer["expectedArrival"]
    assert offer["matchReason"]["need"] == 200
    assert offer["pickupArea"] == "Connaught Place"
    assert "pickupAddress" not in offer  # D27
    assert [d["name"] for d in offer["dishes"]] == ["Dal", "Rice"]


def test_another_sites_incharge_cannot_see_the_inbox(world, offered):
    with pytest.raises(ServiceError) as e:
        list_offers(world.ports().store, world.ports().listings, "S3", **incharge("S2"))
    assert e.value.status == 403


def test_org_admin_sees_own_sites_offers(world, offered):
    admin = {"user_id": "u-admin", "membership": Membership("ORG_ADMIN", "O1", "ACTIVE")}
    assert (
        len(list_offers(world.ports().store, world.ports().listings, "S2", **admin)["items"]) == 1
    )


# --- accept -------------------------------------------------------------------------------


def test_accept_makes_plates_unclaimed_and_creates_no_job(
    world, offered, events, audit_log, ddb, core_table
):
    events()  # drop planning events
    result = accept(world, offered["S3"])
    share = {s["siteId"]: s for s in world.shares()}["S3"]
    assert share["state"] == "ACCEPTED"
    assert (share["platesAccepted"], share["platesUnclaimed"]) == (200, 200)  # criterion 15
    assert share["gsi4pk"] == "ORG#O1#OPENSHARES"
    assert result.remainder == 0
    jobs = ddb.query(
        TableName=core_table,
        KeyConditionExpression="pk = :pk AND begins_with(sk, :j)",
        ExpressionAttributeValues={":pk": to_attr(f"LST#{world.LISTING}"), ":j": to_attr("JOB#")},
    )["Items"]
    assert jobs == []
    types = [e["type"] for e in events()]
    assert "ShareAccepted" in types and "DecisionMade" in types
    assert world.meta()["state"] == "PARTLY_MATCHED"
    assert offered["S3"]["shareId"] in world.offers.cancelled
    logged = {a["action"] for a in audit_log()}
    assert {"SHARE_ACCEPTED", "DECISION_MADE"} <= logged  # criterion 17


def test_all_shares_accepted_matches_the_listing(world, offered):
    accept(world, offered["S3"])
    accept(world, offered["S2"])
    assert world.meta()["state"] == "MATCHED"


def test_second_accept_gets_share_not_offered(world, offered):  # criterion 10
    accept(world, offered["S3"])
    with pytest.raises(ServiceError) as e:
        accept(world, offered["S3"])
    assert (e.value.status, e.value.code) == (409, "SHARE_NOT_OFFERED")


def test_concurrent_accept_loses_cleanly(world, offered, monkeypatch):
    """Both read Offered; the slower commit hits the conditional write and re-reads."""
    import annasetu.services.matching as svc

    real = svc.listing_state_after
    calls = {"n": 0}

    def racing(*a, **k):
        calls["n"] += 1
        if calls["n"] == 1:
            accept(world, offered["S3"])  # the other In-charge's phone wins meanwhile
        return real(*a, **k)

    monkeypatch.setattr(svc, "listing_state_after", racing)
    with pytest.raises(ServiceError) as e:
        accept(world, offered["S3"])
    assert e.value.code == "SHARE_NOT_OFFERED"


def test_accept_after_reply_window_is_refused(world, offered):
    with pytest.raises(ServiceError) as e:
        accept(world, offered["S3"], at=world.NOW + timedelta(minutes=10))
    assert e.value.code == "SHARE_NOT_OFFERED"


def test_partial_accept_keeps_the_rest_as_remainder(world, offered):  # criterion 11
    result = accept(world, offered["S3"], plates=150)
    share = {s["siteId"]: s for s in world.shares()}["S3"]
    assert (share["platesAccepted"], share["platesUnclaimed"]) == (150, 150)
    assert result.remainder == 50


@pytest.mark.parametrize("plates", [0, 201, -5, True, "10"])
def test_plates_out_of_range_is_validation(world, offered, plates):
    with pytest.raises(ServiceError) as e:
        accept(world, offered["S3"], plates=plates)
    assert e.value.code == "VALIDATION_FAILED"


def test_only_the_offered_sites_incharge_can_accept(world, offered):
    with pytest.raises(ServiceError) as e:
        accept(world, offered["S3"], site_id="S2")
    assert e.value.status == 403


def test_expired_food_needs_explicit_accept_with_reason(world, offered):
    from annasetu.domain.decision import DecisionError

    late = world.NOW + timedelta(minutes=2)
    world.put({**world.meta(), "expired": True})
    with pytest.raises(DecisionError) as e:
        accept(world, offered["S3"], at=late)
    assert e.value.code == "ACCEPT_REQUIRED"
    accept(world, offered["S3"], at=late, decision="ACCEPT", reason="Will reheat now")


def test_unknown_share_is_404(world):
    world.listing()
    with pytest.raises(ServiceError) as e:
        accept(world, {"shareId": "nope", "siteId": "S1"})
    assert e.value.status == 404
