"""Recipients table and current holder (notifications 01, spec table v1, D90)."""

import pytest

from annasetu.domain.audit import SYSTEM_ACTOR, Actor
from annasetu.domain.events import DomainEvent
from annasetu.domain.notifications import (
    EMAIL,
    IN_APP,
    PUSH,
    JobCtx,
    ListingContext,
    ShareCtx,
    closes,
    current_holders,
    recipients,
)

L = "L1"
CTX = ListingContext(
    listing_id=L,
    donor_id="D1",
    donor_users=("donor",),
    shares={
        "S1": ShareCtx(site_id="site1", org_id="org1", state="ACCEPTED", plates_unclaimed=0),
        "S2": ShareCtx(site_id="site2", org_id="org2", state="ACCEPTED", plates_unclaimed=5),
        "S3": ShareCtx(site_id="site3", org_id="org1", state="REJECTED", plates_unclaimed=0),
    },
    jobs={
        "J1": JobCtx(share_id="S1", volunteer_id="vol1", state="PICKED_UP"),
        "J2": JobCtx(share_id="S2", volunteer_id="vol2", state="ASSIGNED"),
        "J3": JobCtx(share_id="S1", volunteer_id="vol3", state="CANCELLED"),
    },
    site_incharges={"site1": ("si1",), "site2": ("si2",), "site3": ("si3",)},
    org_admins={"org1": ("oa1",), "org2": ("oa2",)},
    platform_admins=("pa",),
)


def ev(type_, entity_id, data=None, actor=SYSTEM_ACTOR, event_id="E1"):
    return DomainEvent.create(
        type=type_, listing_id=L, entity_id=entity_id, actor=actor, data=data, event_id=event_id
    )


def who(rs):
    return {r.user_id: r for r in rs}


SHARE_DATA = {"siteId": "site1", "orgId": "org1"}
JOB_DATA = {"shareId": "S1", "siteId": "site1", "orgId": "org1", "volunteerId": "vol1"}
ON_LISTING = {"donor", "si1", "si2", "vol1", "vol2", "oa1", "oa2"}

# (event type, entity, data, expected users, notification type, action-needed users)
ROWS = [
    ("ShareOffered", "S1", SHARE_DATA, {"si1"}, "OFFER_NEW", {"si1"}),
    ("OfferReminder", "S1", {"siteId": "site1"}, {"si1"}, "OFFER_REMINDER", {"si1"}),
    ("ShareAccepted", "S1", SHARE_DATA, {"donor", "si1", "vol1", "oa1"}, "SHARE_ACCEPTED", set()),
    ("ShareRejected", "S1", SHARE_DATA, {"donor", "si1", "vol1", "oa1"}, "SHARE_REJECTED", set()),
    ("ShareTimedOut", "S1", SHARE_DATA, {"donor", "si1", "vol1", "oa1"}, "SHARE_TIMED_OUT", set()),
    ("ShareCancelled", "S1", SHARE_DATA, {"donor", "si1", "vol1", "oa1"}, "SHARE_CANCELLED", set()),
    ("MatchingExhausted", L, {"plates": 4}, {"donor"}, "MATCHING_EXHAUSTED", {"donor"}),
    ("JobAssigned", "J1", JOB_DATA, {"donor", "si1", "oa1"}, "JOB_ASSIGNED", set()),
    ("JobReleased", "J1", JOB_DATA, {"donor", "si1", "oa1"}, "JOB_RELEASED", set()),
    (
        "ClockAlert",
        L,
        {"kind": "CLOCK_50"},
        {"donor", "si1", "si2", "vol1", "vol2"},
        "CLOCK_50",
        set(),
    ),
    (
        "ListingReassessed",
        L,
        {"shortened": True},
        {"donor", "si1", "si2", "vol1", "vol2"},
        "SAFE_UNTIL_SHORTENED",
        set(),
    ),
    ("JobArrivalCaution", "J1", JOB_DATA, {"donor", "si1", "vol1"}, "ARRIVAL_CAUTION", set()),
    ("JobPickedUp", "J1", JOB_DATA, {"donor", "si1", "vol2", "oa1"}, "JOB_PICKED_UP", set()),
    (
        "JobRejectedAtPickup",
        "J1",
        JOB_DATA,
        {"donor", "si1", "vol2", "oa1"},
        "JOB_REJECTED_AT_PICKUP",
        set(),
    ),
    (
        "SplitProofUploaded",
        "J1",
        {**JOB_DATA, "otherVolunteers": ["vol2"]},
        {"donor", "si1", "vol2", "oa1"},
        "SPLIT_PROOF_UPLOADED",
        set(),
    ),
    ("SplitProofSkipped", "J1", JOB_DATA, {"oa1"}, "SPLIT_PROOF_FAILED", {"oa1"}),
    ("JobHandedOver", "J1", JOB_DATA, {"donor", "si1"}, "JOB_HANDED_OVER", set()),
    ("HandoverNotConfirmed", "J1", JOB_DATA, {"si1"}, "HANDOVER_NOT_CONFIRMED", {"si1"}),
    ("JobDelivered", "J1", JOB_DATA, {"donor", "vol1", "oa1"}, "JOB_DELIVERED", set()),
    ("JobDiscarded", "J1", JOB_DATA, {"donor", "si1", "vol1", "oa1"}, "JOB_DISCARDED", set()),
    ("SiteOutcomeReminder", "J1", {**JOB_DATA, "n": 1}, {"si1"}, "SITE_OUTCOME_REMINDER", set()),
    (
        "DecisionMade",
        "J1",
        {"decision": "ACCEPT", "auditEntryId": "A1", "notifyPlatformAdmin": False},
        ON_LISTING,
        "DECISION",
        set(),
    ),
]


@pytest.mark.parametrize(("etype", "entity", "data", "users", "ntype", "action"), ROWS)
def test_recipients_table_row(etype, entity, data, users, ntype, action):
    rs = recipients(ev(etype, entity, data), CTX)
    assert set(who(rs)) == users
    assert {r.type for r in rs} == {ntype}
    assert {r.user_id for r in rs if r.action_needed} == action
    for r in rs:
        expected = {IN_APP, EMAIL, PUSH} if r.action_needed else {IN_APP}
        assert r.channels == expected


def test_unknown_or_quiet_events_have_no_recipients():
    assert recipients(ev("ListingConfirmed", L), CTX) == []
    assert recipients(ev("ListingReassessed", L, {"shortened": False}), CTX) == []


def test_criterion_1_offer_goes_only_to_that_sites_incharge_with_all_channels():
    (r,) = recipients(ev("ShareOffered", "S2", {"siteId": "site2", "orgId": "org2"}), CTX)
    assert (r.user_id, r.role, r.scope_id) == ("si2", "SITE_INCHARGE", "site2")
    assert r.channels == {IN_APP, EMAIL, PUSH}
    assert r.dedupe_key == "OFFER_NEW#S2#si2"
    assert r.deep_link == "/offers?role=SITE_INCHARGE:site2"


def test_criterion_4_first_volunteer_alert_pushes_re_alerts_are_in_app_only():
    data = {"siteId": "site1", "orgId": "org1", "recipients": ["va", "vb"], "round": 1}
    first = recipients(ev("ShareNeedsVolunteers", "S1", data), CTX)
    assert {r.user_id for r in first} == {"va", "vb"}
    assert all(r.type == "SHARE_NEEDS_VOLUNTEERS" and r.action_needed for r in first)
    assert all((r.role, r.scope_id) == ("VOLUNTEER", "org1") for r in first)
    again = recipients(ev("ShareNeedsVolunteers", "S1", {**data, "round": 2}), CTX)
    assert all(r.type == "SHARE_REALERT" and r.channels == {IN_APP} for r in again)
    assert {r.dedupe_key for r in again} == {"SHARE_REALERT#S1#2#va", "SHARE_REALERT#S1#2#vb"}


def test_criterion_4_unavailable_volunteers_get_nothing():
    data = {"siteId": "site1", "orgId": "org1", "recipients": [], "round": 1}
    assert recipients(ev("ShareNeedsVolunteers", "S1", data), CTX) == []


@pytest.mark.parametrize("kind", ["CLOCK_15", "CLOCK_PASSED"])
def test_criterion_5_urgent_clock_alert_pushes_only_to_current_holders(kind):
    rs = who(recipients(ev("ClockAlert", L, {"kind": kind}), CTX))
    # J1 picked up → vol1 holds it; J2 assigned and S2 has unclaimed Plates → Donor holds part.
    assert {u for u, r in rs.items() if r.action_needed} == {"vol1", "donor"}
    assert rs["si1"].channels == {IN_APP}
    assert rs["vol2"].channels == {IN_APP}
    assert {r.type for r in rs.values()} == {kind}


def test_criterion_6_accepting_expired_food_escalates_to_platform_admin():
    data = {"decision": "ACCEPT", "auditEntryId": "A9", "notifyPlatformAdmin": True}
    rs = who(recipients(ev("DecisionMade", "J1", data), CTX))
    assert set(rs) == ON_LISTING | {"pa"}
    assert rs["pa"].action_needed and rs["pa"].role == "PLATFORM_ADMIN"
    assert rs["pa"].scope_id is None
    assert not any(r.action_needed for u, r in rs.items() if u != "pa")
    assert rs["pa"].dedupe_key == "DECISION#A9#pa"


def test_the_actor_is_not_told_about_their_own_act():
    actor = Actor(user_id="si1", role="SITE_INCHARGE")
    rs = recipients(ev("ShareAccepted", "S1", SHARE_DATA, actor=actor), CTX)
    assert "si1" not in who(rs)


def test_repeatable_alerts_dedupe_per_event():
    a = recipients(ev("MatchingExhausted", L, {}, event_id="E1"), CTX)
    b = recipients(ev("MatchingExhausted", L, {}, event_id="E2"), CTX)
    assert a[0].dedupe_key != b[0].dedupe_key


def test_offer_closes_on_any_share_answer():
    (r,) = recipients(ev("ShareOffered", "S1", SHARE_DATA), CTX)
    assert set(r.closes_on) >= {"ShareAccepted", "ShareRejected", "ShareTimedOut"}
    assert r.close_key == "SHARE#S1"


@pytest.mark.parametrize(
    ("etype", "entity", "data", "key", "types"),
    [
        ("ShareAccepted", "S1", SHARE_DATA, "SHARE#S1", {"OFFER_NEW", "OFFER_REMINDER"}),
        ("ShareTimedOut", "S1", SHARE_DATA, "SHARE#S1", {"OFFER_NEW", "OFFER_REMINDER"}),
        ("JobDelivered", "J1", JOB_DATA, "JOB#J1", {"HANDOVER_NOT_CONFIRMED"}),
        ("SiteOutcomeRecorded", "J1", JOB_DATA, "JOB#J1", {"SITE_OUTCOME_REMINDER"}),
        ("RemainderDiscarded", L, {}, f"LST#{L}", {"MATCHING_EXHAUSTED"}),
        ("ShareOffered", "S1", SHARE_DATA, f"LST#{L}", {"MATCHING_EXHAUSTED"}),
    ],
)
def test_closes(etype, entity, data, key, types):
    found = dict(closes(ev(etype, entity, data)))
    assert types <= set(found[key])


def test_last_claim_closes_volunteer_alerts_but_partial_claim_does_not():
    full = dict(closes(ev("JobAssigned", "J1", {**JOB_DATA, "platesUnclaimed": 0})))
    assert {"SHARE_NEEDS_VOLUNTEERS", "SHARE_REALERT"} <= set(full["SHARE#S1"])
    part = dict(closes(ev("JobAssigned", "J1", {**JOB_DATA, "platesUnclaimed": 3})))
    assert "SHARE#S1" not in part


def test_closes_on_matches_closes_for_every_row():
    """`closesOn` stored on a notification must list exactly the events that close it."""
    for etype, entity, data, *_ in ROWS:
        for r in recipients(ev(etype, entity, data), CTX):
            for closing in r.closes_on:
                sample = {**JOB_DATA, **SHARE_DATA, "platesUnclaimed": 0, "shortened": True}
                ent = entity if not r.close_key.startswith("LST#") else L
                found = dict(closes(ev(closing, ent, sample)))
                assert r.type in found.get(r.close_key, ()), (r.type, closing)


@pytest.mark.parametrize(
    ("state", "holder"),
    [
        ("ASSIGNED", ("donor", "DONOR", "D1")),
        ("PICKED_UP", ("vol1", "VOLUNTEER", "org1")),
        ("HANDED_OVER", ("si1", "SITE_INCHARGE", "site1")),
        ("DELIVERED", ("si1", "SITE_INCHARGE", "site1")),
    ],
)
def test_current_holder_per_job_state(state, holder):
    ctx = ListingContext(
        listing_id=L,
        donor_id="D1",
        donor_users=("donor",),
        shares={"S1": ShareCtx("site1", "org1", "ACCEPTED", 0)},
        jobs={"J1": JobCtx("S1", "vol1", state)},
        site_incharges={"site1": ("si1",)},
        org_admins={},
        platform_admins=(),
    )
    assert {(h.user_id, h.role, h.scope_id) for h in current_holders(ctx)} == {holder}


def test_donor_holds_food_before_any_claim_and_nobody_after_discard():
    base = dict(listing_id=L, donor_id="D1", donor_users=("donor",), org_admins={})
    before = ListingContext(**base, shares={}, jobs={}, site_incharges={}, platform_admins=())
    assert {h.user_id for h in current_holders(before)} == {"donor"}
    after = ListingContext(
        **base,
        shares={"S1": ShareCtx("site1", "org1", "COMPLETED", 0)},
        jobs={"J1": JobCtx("S1", "vol1", "DISCARDED")},
        site_incharges={"site1": ("si1",)},
        platform_admins=(),
    )
    assert current_holders(after) == []


def test_headcount_reminder_goes_in_app_to_that_sites_incharge():
    data = {"siteId": "site1", "orgId": "org1", "date": "2026-12-18", "mealServiceId": "ms-d",
            "mealServiceName": "Dinner", "startsAt": "2026-12-18T13:30:00.000Z"}  # fmt: skip
    (r,) = recipients(ev("HeadcountMissing", "site1", data), CTX)
    assert (r.user_id, r.type, r.action_needed) == ("si1", "HEADCOUNT_REMINDER", False)
    assert r.channels == {IN_APP}  # D90
    assert r.dedupe_key == "HEADCOUNT_REMINDER#site1#2026-12-18#ms-d#si1"
    assert r.deep_link == "/site?role=SITE_INCHARGE:site1"
    assert r.params["mealServiceName"] == "Dinner"
