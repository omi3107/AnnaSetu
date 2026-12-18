"""Seam 2: food safety use cases against moto DynamoDB + EventBridge, fake Scheduler.

Drafts and the deciding person are test fixtures until speak-to-list 02 and
accounts-roles 02 exist.
"""

from datetime import UTC, datetime, timedelta

import pytest

from annasetu.adapters.dynamo_codec import from_item, to_attr, to_item
from annasetu.adapters.event_publisher import EventBridgePublisher
from annasetu.adapters.listing_store import ListingStore
from annasetu.adapters.unit_of_work import UnitOfWork
from annasetu.config.loader import load_config
from annasetu.domain.audit import Actor
from annasetu.domain.decision import DecisionError
from annasetu.domain.roles import ActiveRole
from annasetu.domain.safety import SafetyRules
from annasetu.services.food_safety import (
    ServiceError,
    cancel_clock_alerts,
    confirm_listing,
    get_label,
    handle_clock_alert,
    preview_listing,
    reassess_listing,
)

RULES = SafetyRules.from_data("safety_rules_v1", load_config("safety_rules_v1").data)
COOKED = datetime(2026, 12, 19, 12, 30, tzinfo=UTC)  # 18:00 IST
NOW = COOKED + timedelta(hours=1)
DONOR = ActiveRole("u-donor", "DONOR", "d1")
DONOR_ACTOR = Actor("u-donor", "DONOR:d1")
VOLUNTEER = Actor("u-vol", "VOLUNTEER:o1")
L = "01JLISTING0000000000ABCDEF"


class FakeScheduler:
    def __init__(self):
        self.active: dict[str, list[tuple[str, datetime]]] = {}
        self.calls: list[str] = []

    def schedule(self, listing_id, alerts, safe_until):
        self.calls.append("schedule")
        self.active[listing_id] = [(a.kind, a.at) for a in alerts]
        return [f"clock-{listing_id}-{a.kind}" for a in alerts]

    def cancel(self, listing_id):
        self.calls.append("cancel")
        self.active.pop(listing_id, None)


@pytest.fixture
def uow(ddb, core_table, audit_table, events_client, sqs_client, domain_bus, dead_letter_url):
    publisher = EventBridgePublisher(
        events_client,
        sqs_client,
        bus_name=domain_bus["name"],
        dead_letter_url=dead_letter_url,
        sleep=lambda _s: None,
    )
    return UnitOfWork(ddb, core_table=core_table, audit_table=audit_table, publisher=publisher)


@pytest.fixture
def store(ddb, core_table):
    return ListingStore(ddb, core_table=core_table)


@pytest.fixture
def scheduler():
    return FakeScheduler()


@pytest.fixture
def seed(ddb, core_table):
    def _seed(dishes=(("Dal", ["DAL"], None),), **meta):
        item = {
            "pk": f"LST#{L}",
            "sk": "META",
            "listingId": L,
            "donorId": "d1",
            "state": "DRAFT",
            "plates": 120,
            "cookedAt": COOKED.isoformat(),
            "holdingState": "HOT",
            "servedOrDisplayed": False,
            "createdAt": "2026-12-19T13:20:00.000Z",
            "gsi1pk": "DONOR#d1",
            "gsi1sk": "LST#DRAFT#2026-12-19T13:20:00.000Z",
            "pickupAddress": {"area": "Karol Bagh"},
            "version": 1,
            **meta,
        }
        ddb.put_item(TableName=core_table, Item=to_item(item))
        for i, (name, cats, holding) in enumerate(dishes):
            ddb.put_item(
                TableName=core_table,
                Item=to_item(
                    {
                        "pk": f"LST#{L}",
                        "sk": f"DISH#{i}",
                        "name": name,
                        "foodCategories": cats,
                        "holdingState": holding,
                        "diet": "VEG",
                        "allergens": [],
                    }
                ),
            )

    return _seed


@pytest.fixture
def audit_log(ddb, audit_table):
    def _read():
        items = ddb.query(
            TableName=audit_table,
            KeyConditionExpression="pk = :pk",
            ExpressionAttributeValues={":pk": to_attr(f"LST#{L}")},
        )["Items"]
        return [from_item(i) for i in items]

    return _read


@pytest.fixture
def events(drain, domain_bus):
    return lambda: [b["detail"] for b in drain(domain_bus["capture_url"])]


def listing(ddb, core_table):
    raw = ddb.get_item(TableName=core_table, Key=to_item({"pk": f"LST#{L}", "sk": "META"}))
    return from_item(raw["Item"])


def confirm(uow, store, scheduler, decision=None, reason=None, now=NOW):
    return confirm_listing(
        uow,
        store,
        scheduler,
        L,
        viewer=DONOR,
        actor=DONOR_ACTOR,
        decision=decision,
        reason=reason,
        now=now,
        rules=RULES,
    )


# --- preview (criterion 13) ---


def test_preview_returns_verdict_and_writes_nothing(seed, store, audit_log, ddb, core_table):
    seed()
    preview = preview_listing(store, L, viewer=DONOR, now=NOW, rules=RULES)
    assert preview["verdict"] == "SAFE"
    assert preview["safeUntil"] == "2026-12-19T16:30:00.000Z"
    assert audit_log() == []
    assert listing(ddb, core_table)["version"] == 1


def test_preview_shows_worst_case_assumptions(seed, store):
    seed(
        dishes=[("Roti", ["ROTI_BREAD"], None)],
        cookedAtUnknown=True,
        cookedAt=None,
        holdingState=None,
    )
    preview = preview_listing(store, L, viewer=DONOR, now=NOW, rules=RULES)
    codes = [r["code"] for r in preview["reasons"]]
    assert preview["verdict"] == "CAUTION"
    assert {"COOKED_TIME_ASSUMED", "HOLDING_STATE_ASSUMED"} <= set(codes)
    assert preview["cookedAt"] == "2026-12-19T11:20:00.000Z"  # 2 h before createdAt


def test_preview_by_another_donor_is_refused(seed, store):
    seed()
    with pytest.raises(ServiceError) as e:
        preview_listing(store, L, viewer=ActiveRole("x", "DONOR", "d2"), now=NOW, rules=RULES)
    assert (e.value.status, e.value.code) == (403, "NOT_YOURS")


def test_cooked_time_in_the_future_is_a_validation_error(seed, store):
    seed(cookedAt=(NOW + timedelta(minutes=5)).isoformat())
    with pytest.raises(ServiceError) as e:
        preview_listing(store, L, viewer=DONOR, now=NOW, rules=RULES)
    assert (e.value.status, e.value.code) == (400, "VALIDATION_FAILED")


# --- confirm (criteria 11, 12, 14, 17) ---


def test_confirm_safe_listing_stores_snapshot_audit_events_and_alerts(
    seed, uow, store, scheduler, audit_log, events, ddb, core_table
):
    seed()
    result = confirm(uow, store, scheduler)

    stored = listing(ddb, core_table)
    assert stored["state"] == "OPEN" and stored["verdict"] == "SAFE"
    assert stored["rulesVersion"] == "safety_rules_v1"
    assert stored["safeUntil"] == "2026-12-19T16:30:00.000Z"
    assert stored["gsi1sk"] == "LST#OPEN#2026-12-19T13:20:00.000Z"
    assert stored["fssaiLabel"]["lastConsumptionAt"] == "2026-12-19T16:30:00.000Z"
    assert stored["scheduleIds"] == result.schedule_names
    assert len(result.schedule_names) == 3
    assert [k for k, _ in scheduler.active[L]] == ["CLOCK_50", "CLOCK_15", "CLOCK_PASSED"]

    entries = {e["action"]: e for e in audit_log()}
    assert set(entries) == {"VERDICT_SET", "DECISION_MADE"}
    assert entries["VERDICT_SET"]["toState"] == "OPEN"
    assert entries["VERDICT_SET"]["snapshot"]["verdict"] == "SAFE"
    assert entries["DECISION_MADE"]["rulesVersion"] == "safety_rules_v1"
    assert sorted(e["type"] for e in events()) == ["DecisionMade", "ListingConfirmed"]


def test_criterion_11_unsafe_without_accept_is_refused_and_nothing_changes(
    seed, uow, store, scheduler, audit_log, ddb, core_table
):
    seed(dishes=[("Fruit chaat", ["CUT_FRUIT_SALAD"], None)])
    with pytest.raises(DecisionError) as e:
        confirm(uow, store, scheduler)
    assert e.value.code == "ACCEPT_REQUIRED"
    assert listing(ddb, core_table)["state"] == "DRAFT"
    assert audit_log() == [] and scheduler.calls == []


def test_criterion_12_unsafe_accepted_with_reason_opens_and_flags_platform_admin(
    seed, uow, store, scheduler, audit_log, events, ddb, core_table
):
    seed(dishes=[("Fruit chaat", ["CUT_FRUIT_SALAD"], None)])
    confirm(uow, store, scheduler, "ACCEPT", "Shelter serves within the hour")

    assert listing(ddb, core_table)["state"] == "OPEN"
    decision = next(e for e in audit_log() if e["action"] == "DECISION_MADE")
    assert decision["decision"] == "ACCEPT"
    assert decision["snapshot"]["verdict"] == "UNSAFE"
    made = next(e for e in events() if e["type"] == "DecisionMade")
    assert made["data"]["notifyPlatformAdmin"] is True


def test_criterion_17_reject_without_reason_is_validation(seed, uow, store, scheduler):
    seed()
    with pytest.raises(DecisionError) as e:
        confirm(uow, store, scheduler, "REJECT", "")
    assert e.value.code == "REASON_REQUIRED"


def test_confirm_twice_is_invalid_transition(seed, uow, store, scheduler):
    seed()
    confirm(uow, store, scheduler)
    with pytest.raises(ServiceError) as e:
        confirm(uow, store, scheduler)
    assert (e.value.status, e.value.code) == (409, "INVALID_TRANSITION")


def test_confirm_already_expired_sets_flag_and_schedules_nothing(
    seed, uow, store, scheduler, ddb, core_table
):
    seed()
    late = COOKED + timedelta(hours=5)
    confirm(uow, store, scheduler, "ACCEPT", "Serving right away", now=late)
    stored = listing(ddb, core_table)
    assert stored["expired"] is True and stored["scheduleIds"] == []
    assert scheduler.calls == []


def test_confirm_with_little_time_left_schedules_remaining_alerts_only(seed, uow, store, scheduler):
    seed()
    confirm(uow, store, scheduler, now=COOKED + timedelta(hours=3, minutes=50))
    assert [k for k, _ in scheduler.active[L]] == ["CLOCK_PASSED"]


def test_scheduler_failure_does_not_undo_the_confirm(seed, uow, store, ddb, core_table):
    class Broken(FakeScheduler):
        def schedule(self, *a):
            raise RuntimeError("scheduler down")

    seed()
    confirm(uow, store, Broken())
    assert listing(ddb, core_table)["state"] == "OPEN"


# --- clock alerts (criterion 14) ---


def payload(kind, safe_until="2026-12-19T16:30:00.000Z"):
    return {"listingId": L, "kind": kind, "safeUntil": safe_until}


def test_each_alert_publishes_once(seed, uow, store, scheduler, events, audit_log):
    seed()
    confirm(uow, store, scheduler)
    events()
    at = NOW + timedelta(hours=2)
    assert handle_clock_alert(uow, store, payload("CLOCK_50"), now=at) == "SENT"
    assert handle_clock_alert(uow, store, payload("CLOCK_50"), now=at) == "SKIPPED_DUPLICATE"
    published = events()
    assert [(e["type"], e["data"]["kind"]) for e in published] == [("ClockAlert", "CLOCK_50")]
    assert "CLOCK_ALERT" in [e["action"] for e in audit_log()]


def test_passed_alert_sets_expired_flag(seed, uow, store, scheduler, ddb, core_table):
    seed()
    confirm(uow, store, scheduler)
    assert handle_clock_alert(uow, store, payload("CLOCK_PASSED"), now=NOW + timedelta(hours=3))
    assert listing(ddb, core_table)["expired"] is True


def test_no_alert_after_listing_closed_and_schedules_cancelled(
    seed, uow, store, scheduler, ddb, core_table
):
    seed()
    confirm(uow, store, scheduler)
    ddb.update_item(
        TableName=core_table,
        Key=to_item({"pk": f"LST#{L}", "sk": "META"}),
        UpdateExpression="SET #s = :s",
        ExpressionAttributeNames={"#s": "state"},
        ExpressionAttributeValues={":s": to_attr("WITHDRAWN")},
    )
    cancel_clock_alerts(scheduler, L)
    assert L not in scheduler.active
    assert handle_clock_alert(uow, store, payload("CLOCK_15"), now=NOW) == "SKIPPED_INACTIVE"


def test_alert_for_an_old_safe_until_is_stale(seed, uow, store, scheduler):
    seed()
    confirm(uow, store, scheduler)
    old = payload("CLOCK_15", "2026-12-19T20:00:00.000Z")
    assert handle_clock_alert(uow, store, old, now=NOW) == "SKIPPED_STALE"


# --- Reassessment (criteria 15, 16) ---


def open_listing(seed, uow, store, scheduler, holding="HOT"):
    seed(holdingState=holding, dishes=[("Dal", ["DAL"], None), ("Roti", ["ROTI_BREAD"], None)])
    confirm(uow, store, scheduler)


def pickup(uow, store, scheduler, holding, now=NOW + timedelta(minutes=10)):
    return reassess_listing(
        uow, store, scheduler, L, holding_state=holding, actor=VOLUNTEER, now=now, rules=RULES
    )


def test_criterion_15_earlier_safe_until_reschedules_audits_and_notifies(
    seed, uow, store, scheduler, audit_log, events, ddb, core_table
):
    open_listing(seed, uow, store, scheduler)
    events()
    r = pickup(uow, store, scheduler, "ROOM_TEMP")

    assert r.shortened is True
    stored = listing(ddb, core_table)
    assert stored["safeUntil"] == "2026-12-19T14:30:00.000Z"
    assert stored["fssaiLabel"]["lastConsumptionAt"] == "2026-12-19T14:30:00.000Z"
    assert stored["fssaiLabel"]["updatedAfterPickup"] is True
    assert scheduler.calls[-2:] == ["cancel", "schedule"]
    assert scheduler.active[L][-1][1] == datetime(2026, 12, 19, 14, 30, tzinfo=UTC)
    shortened = next(e for e in audit_log() if e["action"] == "SAFE_UNTIL_SHORTENED")
    assert shortened["snapshot"]["previousSafeUntil"] == "2026-12-19T16:30:00.000Z"
    assert shortened["actorRole"] == "VOLUNTEER:o1"
    (event,) = events()
    assert event["type"] == "ListingReassessed" and event["data"]["shortened"] is True


def test_criterion_16_later_safe_until_keeps_old_and_does_not_reschedule(
    seed, uow, store, scheduler, audit_log, ddb, core_table
):
    open_listing(seed, uow, store, scheduler, holding="ROOM_TEMP")
    calls = len(scheduler.calls)
    r = pickup(uow, store, scheduler, "CHILLED")

    assert r.shortened is False
    assert listing(ddb, core_table)["safeUntil"] == "2026-12-19T14:30:00.000Z"
    assert len(scheduler.calls) == calls
    assert "REASSESSED" in [e["action"] for e in audit_log()]


def test_reassessment_of_an_expired_listing_stays_expired(
    seed, uow, store, scheduler, ddb, core_table
):
    open_listing(seed, uow, store, scheduler, holding="ROOM_TEMP")
    r = pickup(uow, store, scheduler, "HOT", now=COOKED + timedelta(hours=2, minutes=5))
    assert r.shortened is False
    assert r.assessment["expired"] is True and r.assessment["verdict"] == "UNSAFE"
    assert listing(ddb, core_table)["expired"] is True


def test_reassessment_of_a_draft_is_invalid(seed, uow, store, scheduler):
    seed()
    with pytest.raises(ServiceError) as e:
        pickup(uow, store, scheduler, "HOT")
    assert e.value.code == "INVALID_TRANSITION"


# --- FSSAI Label ---


def test_label_includes_source_after_confirm(seed, uow, store, scheduler):
    seed()
    confirm(uow, store, scheduler)
    label = get_label(store, L, donor_name="Sharma Caterers")
    assert label["source"] == {"name": "Sharma Caterers", "area": "Karol Bagh"}
    assert label["listingRef"] == "ABCDEF"
    assert label["foods"] == [{"name": "Dal", "diet": "VEG", "allergens": []}]
