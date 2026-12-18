"""Food safety use cases: preview, confirm, Reassessment, clock alerts, label.

REST handlers (route auth, Idempotency-Key) call these once sign-in and the
draft screen exist (accounts-roles 02, speak-to-list 02). Each state change
goes through the unit of work: Listing update + Audit entries in one
transaction, then domain events (D80, D84). Schedules are created after the
commit; a scheduling failure is logged and never undoes the saved change.
"""

import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from annasetu.adapters.clock_scheduler import ClockScheduler
from annasetu.adapters.listing_store import ListingRecord, ListingStore, listing_key
from annasetu.adapters.unit_of_work import ConflictError, Create, UnitOfWork, Update
from annasetu.domain.audit import SYSTEM_ACTOR, Actor, AuditEntry
from annasetu.domain.clock import CLOCK_PASSED, KINDS, plan_clock_alerts, schedule_name
from annasetu.domain.decision import VerdictSnapshot, record_decision
from annasetu.domain.events import DomainEvent
from annasetu.domain.label import LabelDish, build_fssai_label
from annasetu.domain.roles import ActiveRole
from annasetu.domain.safety import (
    Assessment,
    Dish,
    InvalidSafetyInput,
    SafetyRules,
    assess,
    reassess,
)
from annasetu.domain.timefmt import iso_utc
from annasetu.services.errors import ServiceError

log = logging.getLogger(__name__)

ACTIVE_STATES = ("OPEN", "PARTLY_MATCHED", "MATCHED")


def _load(store: ListingStore, listing_id: str) -> ListingRecord:
    record = store.load(listing_id)
    if record is None:
        raise ServiceError(404, "NOT_FOUND", "Listing not found")
    return record


def _require_donor(viewer: ActiveRole, record: ListingRecord) -> None:
    if viewer.role != "DONOR" or viewer.scope_id != record.meta.get("donorId"):
        raise ServiceError(403, "NOT_YOURS", "Only this Listing's Donor can do this")


def _dt(value: Any) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


def _safety_dishes(record: ListingRecord) -> list[Dish]:
    return [
        Dish(
            name=d["name"],
            food_categories=tuple(d.get("foodCategories") or ()),
            holding_state=d.get("holdingState"),
        )
        for d in record.dishes
    ]


def _label_dishes(record: ListingRecord) -> list[LabelDish]:
    return [
        LabelDish(d["name"], d.get("diet"), tuple(d.get("allergens") or ())) for d in record.dishes
    ]


def _assess_record(record: ListingRecord, now: datetime, rules: SafetyRules) -> Assessment:
    meta = record.meta
    cooked = None if meta.get("cookedAtUnknown") else _dt(meta.get("cookedAt"))
    try:
        return assess(
            _safety_dishes(record),
            holding_state=meta.get("holdingState"),
            cooked_at=cooked,
            on_display=meta.get("servedOrDisplayed"),
            now=now,
            rules=rules,
            listed_at=_dt(meta.get("createdAt")),
        )
    except InvalidSafetyInput as e:
        raise ServiceError(400, "VALIDATION_FAILED", str(e)) from e


def _verdict_fields(a: Assessment) -> dict[str, Any]:
    d = a.to_dict()
    return {
        "verdict": d["verdict"],
        "reasons": d["reasons"],
        "safeUntil": d["safeUntil"],
        "setBy": d["setBy"],
        "expired": d["expired"],
        "assessedAt": d["assessedAt"],
        "rulesVersion": d["rulesVersion"],
        "assessment": d,
    }


def _snapshot(a: Assessment) -> dict[str, Any]:
    return {
        "verdict": a.verdict,
        "safeUntil": iso_utc(a.safe_until),
        "expired": a.expired,
        "rulesVersion": a.rules_version,
        "reasons": [r.to_dict() for r in a.reasons],
    }


def preview_listing(
    store: ListingStore, listing_id: str, *, viewer: ActiveRole, now: datetime, rules: SafetyRules
) -> dict[str, Any]:
    """Preview Verdict for a draft (criterion 13): nothing is written or logged."""
    record = _load(store, listing_id)
    _require_donor(viewer, record)
    return _assess_record(record, now, rules).to_dict()


@dataclass(frozen=True)
class ConfirmResult:
    listing: dict[str, Any]
    schedule_names: list[str]


def confirm_listing(
    uow: UnitOfWork,
    store: ListingStore,
    scheduler: ClockScheduler,
    listing_id: str,
    *,
    viewer: ActiveRole,
    actor: Actor,
    decision: str | None,
    reason: str | None,
    now: datetime,
    rules: SafetyRules,
    extra_changes: Sequence[Create] = (),
    transcripts: Sequence[Mapping[str, Any]] = (),
) -> ConfirmResult:
    """Draft → Open with the Verdict snapshot, Decision and clock alerts (criteria 11, 12, 14).

    Raises DecisionError (400 VALIDATION_FAILED / REASON_REQUIRED, 422 ACCEPT_REQUIRED)
    before anything
    is written, ServiceError for 404/403/409, ConflictError if the draft changed.
    """
    record = _load(store, listing_id)
    _require_donor(viewer, record)
    if record.meta.get("state") != "DRAFT":
        raise ServiceError(409, "INVALID_TRANSITION", "Only a draft can be confirmed")

    a = _assess_record(record, now, rules)
    snapshot = VerdictSnapshot(a.verdict, a.safe_until, a.expired, a.rules_version)
    made = record_decision(
        step="LISTING_CONFIRM",
        listing_id=listing_id,
        entity="LISTING",
        entity_id=listing_id,
        actor=actor,
        decision=decision,
        reason=reason,
        snapshot=snapshot,
        now=now,
    )
    alerts = plan_clock_alerts(
        confirmed_at=now,
        safe_until=a.safe_until,
        now=now,
        half_fraction=rules.clock_half_fraction,
        minutes_before=rules.clock_minutes_before,
    )
    names = [schedule_name(listing_id, x.kind) for x in alerts]
    label = build_fssai_label(listing_id, _label_dishes(record), a)
    changes = {
        "state": "OPEN",
        **_verdict_fields(a),
        "fssaiLabel": label,
        "confirmedAt": iso_utc(now),
        "scheduleIds": names,
    }
    if record.meta.get("gsi1pk"):
        changes["gsi1sk"] = f"LST#OPEN#{record.meta.get('createdAt', '')}"

    verdict_set = AuditEntry.create(
        listing_id=listing_id,
        entity="LISTING",
        entity_id=listing_id,
        action="VERDICT_SET",
        actor=actor,
        rules_version=a.rules_version,
        from_state="DRAFT",
        to_state="OPEN",
        snapshot=_snapshot(a),
        now=now,
    )
    confirmed = DomainEvent.create(
        type="ListingConfirmed",
        listing_id=listing_id,
        entity_id=listing_id,
        actor=actor,
        data={
            "verdict": a.verdict,
            "safeUntil": iso_utc(a.safe_until),
            "expired": a.expired,
            "rulesVersion": a.rules_version,
            "plates": record.meta.get("plates"),
        },
        now=now,
    )
    uow.commit(
        changes=[
            Update(
                key=listing_key(listing_id),
                expected_version=record.version,
                expect={"state": "DRAFT"},
                set=changes,
                remove=["ttl"],  # a confirmed Listing never expires (draft TTL, D86)
            ),
            *extra_changes,  # e.g. the Idempotency-Key record, in the same transaction
        ],
        audit=[verdict_set, made.audit]
        + (
            [
                AuditEntry.create(
                    listing_id=listing_id,
                    entity="LISTING",
                    entity_id=listing_id,
                    action="TRANSCRIPT_RECORDED",
                    actor=actor,
                    rules_version=None,
                    snapshot={"turns": list(transcripts)},
                    now=now,
                )
            ]
            if transcripts
            else []
        ),
        events=[made.event, confirmed],
    )
    _schedule(scheduler, listing_id, alerts, a.safe_until)
    return ConfirmResult(
        listing={
            "listingId": listing_id,
            "state": "OPEN",
            **_verdict_fields(a),
            "fssaiLabel": label,
            "version": record.version + 1,
        },
        schedule_names=names,
    )


def _schedule(scheduler: ClockScheduler, listing_id: str, alerts, safe_until: datetime) -> None:
    if not alerts:
        return
    try:
        scheduler.schedule(listing_id, alerts, safe_until)
    except Exception:
        log.exception("Clock alerts not scheduled", extra={"listingId": listing_id})


@dataclass(frozen=True)
class ReassessResult:
    assessment: dict[str, Any]
    shortened: bool
    previous_safe_until: str


def reassess_listing(
    uow: UnitOfWork,
    store: ListingStore,
    scheduler: ClockScheduler,
    listing_id: str,
    *,
    holding_state: str,
    actor: Actor,
    now: datetime,
    rules: SafetyRules,
) -> ReassessResult:
    """Reassessment at pickup (criteria 15, 16), called by the pickup API
    (jobs-tracking), which checks the caller is the Job's Volunteer."""
    record = _load(store, listing_id)
    meta = record.meta
    if meta.get("state") not in ACTIVE_STATES or "assessment" not in meta:
        raise ServiceError(409, "INVALID_TRANSITION", "Listing is not open for pickup")

    previous = Assessment.from_dict(meta["assessment"])
    r = reassess(
        previous,
        _safety_dishes(record),
        holding_state,
        on_display=meta.get("servedOrDisplayed"),
        now=now,
        rules=rules,
    )
    a = r.assessment
    label = build_fssai_label(
        listing_id,
        _label_dishes(record),
        a,
        updated_after_pickup=r.shortened
        or bool((meta.get("fssaiLabel") or {}).get("updatedAfterPickup")),
    )
    action = "SAFE_UNTIL_SHORTENED" if r.shortened else "REASSESSED"
    audit = AuditEntry.create(
        listing_id=listing_id,
        entity="LISTING",
        entity_id=listing_id,
        action=action,
        actor=actor,
        rules_version=a.rules_version,
        snapshot={
            **_snapshot(a),
            "previousSafeUntil": iso_utc(r.previous_safe_until),
            "holdingState": holding_state,
        },
        now=now,
    )
    event = DomainEvent.create(
        type="ListingReassessed",
        listing_id=listing_id,
        entity_id=listing_id,
        actor=actor,
        data={
            "shortened": r.shortened,
            "previousSafeUntil": iso_utc(r.previous_safe_until),
            "safeUntil": iso_utc(a.safe_until),
            "verdict": a.verdict,
            "expired": a.expired,
            "rulesVersion": a.rules_version,
        },
        now=now,
    )
    uow.commit(
        changes=[
            Update(
                key=listing_key(listing_id),
                expected_version=record.version,
                set={**_verdict_fields(a), "fssaiLabel": label},
            )
        ],
        audit=[audit],
        events=[event],
    )
    if r.shortened:
        _reschedule(scheduler, listing_id, meta, a, rules, now)
    return ReassessResult(a.to_dict(), r.shortened, iso_utc(r.previous_safe_until))


def _reschedule(scheduler, listing_id, meta, a: Assessment, rules: SafetyRules, now) -> None:
    alerts = plan_clock_alerts(
        confirmed_at=_dt(meta.get("confirmedAt")) or now,
        safe_until=a.safe_until,
        now=now,
        half_fraction=rules.clock_half_fraction,
        minutes_before=rules.clock_minutes_before,
    )
    try:
        scheduler.cancel(listing_id)
        if alerts:
            scheduler.schedule(listing_id, alerts, a.safe_until)
    except Exception:
        log.exception("Clock alerts not rescheduled", extra={"listingId": listing_id})


def cancel_clock_alerts(scheduler: ClockScheduler, listing_id: str) -> None:
    """Called when a Listing is Closed or Withdrawn (criterion 14)."""
    scheduler.cancel(listing_id)


def handle_clock_alert(
    uow: UnitOfWork,
    store: ListingStore,
    payload: Mapping[str, Any],
    *,
    now: datetime,
) -> str:
    """Scheduler target: publish `ClockAlert` once per alert; on `CLOCK_PASSED`
    set the Expired flag. Skips closed/withdrawn Listings and alerts made stale
    by a Reassessment. Returns what happened (for logs and tests)."""
    listing_id, kind, safe_until = payload["listingId"], payload["kind"], payload["safeUntil"]
    if kind not in KINDS:
        raise ValueError(f"Unknown clock alert {kind!r}")
    key = f"{kind}@{safe_until}"
    for _attempt in range(2):
        record = store.load(listing_id)
        if record is None or record.meta.get("state") not in ACTIVE_STATES:
            return "SKIPPED_INACTIVE"
        meta = record.meta
        if _dt(meta.get("safeUntil")) != _dt(safe_until):
            return "SKIPPED_STALE"
        sent = list(meta.get("clockAlertsSent") or [])
        if key in sent:
            return "SKIPPED_DUPLICATE"
        changes: dict[str, Any] = {"clockAlertsSent": [*sent, key]}
        if kind == CLOCK_PASSED:
            changes["expired"] = True
        try:
            uow.commit(
                changes=[
                    Update(
                        key=listing_key(listing_id),
                        expected_version=record.version,
                        set=changes,
                    )
                ],
                audit=[
                    AuditEntry.create(
                        listing_id=listing_id,
                        entity="LISTING",
                        entity_id=listing_id,
                        action="LISTING_EXPIRED" if kind == CLOCK_PASSED else "CLOCK_ALERT",
                        actor=SYSTEM_ACTOR,
                        rules_version=meta.get("rulesVersion"),
                        snapshot={
                            "kind": kind,
                            "verdict": meta.get("verdict"),
                            "safeUntil": safe_until,
                            "rulesVersion": meta.get("rulesVersion"),
                        },
                        now=now,
                    )
                ],
                events=[
                    DomainEvent.create(
                        type="ClockAlert",
                        listing_id=listing_id,
                        entity_id=listing_id,
                        actor=SYSTEM_ACTOR,
                        data={"kind": kind, "safeUntil": safe_until},
                        now=now,
                    )
                ],
            )
            return "SENT"
        except ConflictError:
            continue  # changed meanwhile: re-read, maybe it was this alert
    return "SKIPPED_DUPLICATE"


def get_label(store: ListingStore, listing_id: str, *, donor_name: str | None) -> dict[str, Any]:
    """FSSAI Label for anyone on the Listing (caller checks access, D27).
    `donor_name` comes from the Donor profile (accounts-roles)."""
    record = _load(store, listing_id)
    label = record.meta.get("fssaiLabel")
    if not label:
        raise ServiceError(
            409, "INVALID_TRANSITION", "The label exists once the Listing is confirmed"
        )
    area = (record.meta.get("pickupAddress") or {}).get("area")
    return {**label, "source": {"name": donor_name, "area": area}}
