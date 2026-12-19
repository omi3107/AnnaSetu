"""Jobs use cases (jobs-tracking spec, D27, D75, D88, D89).

A Volunteer Claims Plates of an accepted Share: one transaction lowers the
Share's `platesUnclaimed` (optimistic lock on its version) and creates the Job
as Assigned, with its Audit entry and `JobAssigned` event. Drop-out cancels the
Job and returns its Plates. Exact addresses go only to the Job's own Volunteer
(D27, server-side).
"""

import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from annasetu.adapters.job_scheduler import JobScheduler, NoJobScheduler
from annasetu.adapters.job_store import JobStore, job_key
from annasetu.adapters.listing_store import ListingRecord, ListingStore, listing_key
from annasetu.adapters.matching_store import share_key
from annasetu.adapters.tracker import FakeTracker, Position, Tracker
from annasetu.adapters.travel import TravelTimes
from annasetu.adapters.unit_of_work import ConflictError, Create, UnitOfWork, Update
from annasetu.domain.audit import SYSTEM_ACTOR, Actor, AuditEntry
from annasetu.domain.decision import (
    MAX_REASON_CHARS,
    REJECT,
    DecisionError,
    VerdictSnapshot,
    record_decision,
)
from annasetu.domain.events import DomainEvent
from annasetu.domain.ids import new_ulid
from annasetu.domain.jobs import (
    ACTIVE_JOB_STATES,
    ASSIGNED,
    CANCELLED,
    DELIVERED,
    DISCARDED,
    ENDED_JOB_STATES,
    HANDED_OVER,
    MAX_OUTCOME_REMINDERS,
    PICKED_UP,
    REJECTED_AT_PICKUP,
    ChecklistError,
    ClaimError,
    InvalidTransition,
    JobRules,
    OutcomeError,
    arrival_caution,
    arrival_due,
    claim,
    evaluate_checklist,
    job_transition,
    may_watch,
    outcome_reminder_times,
    realert_wait,
    share_progress,
    site_outcome,
    split_duty,
    tracking_leg,
)
from annasetu.domain.matching import (
    ACCEPTED,
    COMPLETED,
    LISTING_CLOSED,
    ShareTally,
    listing_state,
    share_transition,
)
from annasetu.domain.permissions import Membership, Resource
from annasetu.domain.safety import SafetyRules
from annasetu.domain.timefmt import epoch_ms, iso_utc
from annasetu.services import live_updates
from annasetu.services.accounts import authorize
from annasetu.services.errors import ServiceError


@dataclass(frozen=True)
class JobsPorts:
    uow: UnitOfWork
    listings: ListingStore
    store: JobStore
    rules: JobRules
    timers: JobScheduler = field(default_factory=NoJobScheduler)
    tracker: Tracker = field(default_factory=FakeTracker)
    travel: TravelTimes | None = None  # Expected Arrival recompute (D87)
    serve_buffer: timedelta | None = None  # from Match Rules (D87)
    safety_rules: SafetyRules | None = None  # Reassessment at pickup (D85)
    matching: Any = None  # MatchingPorts: Spoilage Clock cancel on Closed (food-safety 04)
    media: Any = None  # MediaStore: Split Proof / Hand-over photos (presigned GET, size check)
    live: Any = None  # services.live_updates.Push: tell tracking screens a position arrived


log = logging.getLogger(__name__)
ALERT = "ALERT"


def alert_timer_name(share_id: str) -> str:
    return f"alert-{share_id}"


def _already_claimed() -> ServiceError:
    return ServiceError(409, "PLATES_ALREADY_CLAIMED", "Someone took these Plates")


def _invalid(e: InvalidTransition) -> ServiceError:
    return ServiceError(409, "INVALID_TRANSITION", str(e))


def _org_status(store: JobStore, org_id: str) -> str | None:
    return store.org_statuses([org_id]).get(org_id)


def _listing(listings: ListingStore, listing_id: str) -> ListingRecord:
    record = listings.load(listing_id)
    if record is None:
        raise ServiceError(404, "NOT_FOUND", "Listing not found")
    return record


def job_resource(job: Mapping[str, Any], record: ListingRecord | None = None) -> Resource:
    return Resource(
        donor_id=record.meta.get("donorId") if record else None,
        site_ids={job["siteId"]},
        org_ids={job["orgId"]},
        volunteer_ids={job["volunteerId"]},
    )


def load_job(store: JobStore, job_id: str) -> dict[str, Any]:
    job = store.job(job_id)
    if job is None:
        raise ServiceError(404, "NOT_FOUND", "Job not found")
    return job


def _profile(store: JobStore, membership: Membership, user_id: str) -> dict[str, Any]:
    profile = store.volunteer(membership.scope_id or "", user_id)
    if profile is None:
        raise ServiceError(403, "ONBOARDING_REQUIRED", "Finish Volunteer setup first")
    return profile


def _area(address: Mapping[str, Any] | None) -> str | None:
    return (address or {}).get("area")


# --- Open Shares -----------------------------------------------------------------------


def _dish_names(record: ListingRecord) -> dict[str, Mapping[str, Any]]:
    return {str(d.get("dishId")): d for d in record.dishes}


def open_share_view(
    share: Mapping[str, Any], record: ListingRecord, site: Mapping[str, Any]
) -> dict[str, Any]:
    """Areas only, never an address or coordinates (D27, D88)."""
    names = _dish_names(record)
    meta = record.meta
    return {
        "shareId": share["shareId"],
        "listingId": share["listingId"],
        "pickupArea": _area(meta.get("pickupAddress")),
        "siteArea": site.get("area"),
        "sensitive": bool(site.get("sensitive")),
        "platesAccepted": int(share.get("platesAccepted") or 0),
        "platesUnclaimed": int(share.get("platesUnclaimed") or 0),
        "distanceKm": (share.get("matchReason") or {}).get("distanceKm"),
        "dishes": [
            {
                "name": names.get(d["dishId"], {}).get("name"),
                "diet": names.get(d["dishId"], {}).get("diet"),
            }
            for d in share.get("dishes") or ()
        ],
        "verdict": meta.get("verdict"),
        "safeUntil": meta.get("safeUntil"),
        "expired": bool(meta.get("expired")),
        "acceptedAt": share.get("decidedAt"),
        "version": share.get("version"),
    }


def open_shares(
    ports: JobsPorts, org_id: str, *, user_id: str, membership: Membership
) -> dict[str, Any]:
    """`GET /orgs/{orgId}/open-shares`: the Volunteer's home list (only when Available)."""
    authorize(user_id, membership, "JOB_ACCEPT", Resource(org_ids={org_id}))
    profile = _profile(ports.store, membership, user_id)
    available = bool(profile.get("available"))
    items = []
    if available:
        for share in ports.store.open_shares(org_id):
            record = ports.listings.load(share["listingId"])
            site = ports.store.site(share["siteId"])
            if record is not None and site is not None and share["state"] == ACCEPTED:
                items.append(open_share_view(share, record, site))
    return {
        "available": available,
        "trainingCompleted": bool(profile.get("trainingCompletedAt")),
        "capacityPlates": profile.get("capacityPlates"),
        "minClaimPlates": ports.rules.min_claim_plates,
        "items": items,
    }


# --- Claim -----------------------------------------------------------------------------


def _open_share_index(share: Mapping[str, Any], unclaimed: int) -> tuple[dict, list[str]]:
    """Sparse GSI4 holds only Accepted Shares with unclaimed Plates (data-model §3.1)."""
    if unclaimed > 0:
        at = share.get("gsi4sk") or share.get("decidedAt") or ""
        return {"gsi4pk": f"ORG#{share['orgId']}#OPENSHARES", "gsi4sk": at}, []
    return {}, ["gsi4pk", "gsi4sk"]


def _job_index(job: Mapping[str, Any], state: str, at: str) -> dict[str, str]:
    return {
        "gsi2pk": f"SITE#{job['siteId']}",
        "gsi2sk": f"JOB#{state}#{at}",
        "gsi3pk": f"VOL#{job['volunteerId']}",
        "gsi3sk": f"JOB#{state}#{at}",
    }


def _require_claimable(store: JobStore, membership: Membership, user_id: str) -> dict:
    profile = _profile(store, membership, user_id)
    if not profile.get("trainingCompletedAt"):
        raise ServiceError(403, "TRAINING_REQUIRED", "Finish the hygiene training first (D20)")
    if not profile.get("available"):
        raise ServiceError(403, "NOT_AVAILABLE", "Turn on Availability to Claim")
    if any(j["state"] in ACTIVE_JOB_STATES for j in store.volunteer_jobs(user_id)):
        raise ServiceError(409, "ACTIVE_JOB_EXISTS", "Finish your current Job first (D74)")
    return profile


def claim_share(
    ports: JobsPorts,
    share_id: str,
    *,
    user_id: str,
    membership: Membership,
    actor: Actor,
    plates: Any,
    now: datetime,
) -> dict[str, Any]:
    """`POST /shares/{id}/claim {plates}` (criteria 2–5). One write wins a race."""
    if isinstance(plates, bool) or not isinstance(plates, int):
        raise ServiceError(
            400,
            "VALIDATION_FAILED",
            "plates must be a whole number",
            {"fields": [{"field": "plates", "code": "REQUIRED"}]},
        )
    for _attempt in range(3):
        share = ports.store.entity(share_id)
        if share is None or not str(share.get("sk", "")).startswith("SHARE#"):
            raise ServiceError(404, "NOT_FOUND", "Share not found")
        authorize(
            user_id,
            membership,
            "JOB_ACCEPT",
            Resource(org_ids={share["orgId"]}),
            org_status=_org_status(ports.store, share["orgId"]),
        )
        profile = _require_claimable(ports.store, membership, user_id)
        if share["state"] != ACCEPTED:
            raise _already_claimed()
        unclaimed = int(share.get("platesUnclaimed") or 0)
        try:
            taken = claim(unclaimed, plates, ports.rules)
        except ClaimError as e:
            if e.code == "PLATES_ALREADY_CLAIMED":
                raise _already_claimed() from e
            raise ServiceError(
                400,
                "VALIDATION_FAILED",
                str(e),
                {"fields": [{"field": "plates", "code": "OUT_OF_RANGE"}]},
            ) from e
        at = iso_utc(now)
        job_id = new_ulid(now_ms=epoch_ms(now))
        left = unclaimed - taken
        index, drop = _open_share_index(share, left)
        job = {
            "jobId": job_id,
            "shareId": share_id,
            "listingId": share["listingId"],
            "siteId": share["siteId"],
            "orgId": share["orgId"],
            "volunteerId": user_id,
            "state": ASSIGNED,
            "plates": taken,
            "assignedAt": at,
            "trackerDeviceId": f"JOB#{job_id}",
            "vehicle": profile.get("vehicle") or "SCOOTER",
            "gsi7pk": f"ENTITY#{job_id}",
            "gsi7sk": "META",
        }
        job.update(_job_index(job, ASSIGNED, at))
        try:
            ports.uow.commit(
                changes=[
                    Update(
                        key=share_key(share["listingId"], share_id),
                        expected_version=int(share["version"]),
                        expect={"state": ACCEPTED, "platesUnclaimed": unclaimed},
                        set={"platesUnclaimed": left, **index},
                        remove=drop,
                    ),
                    Create(key=job_key(share["listingId"], job_id), item=job),
                ],
                audit=[
                    AuditEntry.create(
                        listing_id=share["listingId"],
                        entity="JOB",
                        entity_id=job_id,
                        action="JOB_ASSIGNED",
                        actor=actor,
                        rules_version=ports.rules.version,
                        to_state=ASSIGNED,
                        snapshot={"shareId": share_id, "plates": taken, "platesUnclaimed": left},
                        now=now,
                    )
                ],
                events=[
                    DomainEvent.create(
                        type="JobAssigned",
                        listing_id=share["listingId"],
                        entity_id=job_id,
                        actor=actor,
                        data={
                            "shareId": share_id,
                            "siteId": share["siteId"],
                            "orgId": share["orgId"],
                            "volunteerId": user_id,
                            "plates": taken,
                            "platesUnclaimed": left,
                        },
                        now=now,
                    )
                ],
            )
        except ConflictError:
            continue  # another Claim won meanwhile: re-read and re-check
        if left == 0:
            _cancel_timer(ports.timers, alert_timer_name(share_id))  # fully claimed (D88)
        return job_view(
            {**job, "version": 1},
            _listing(ports.listings, share["listingId"]),
            ports.store.site(share["siteId"]) or {},
            viewer=user_id,
        )
    raise _already_claimed()


# --- Release (drop-out) ----------------------------------------------------------------


def release_job(
    ports: JobsPorts,
    job_id: str,
    *,
    user_id: str,
    membership: Membership,
    actor: Actor,
    reason: Any,
    now: datetime,
) -> dict[str, Any]:
    """`POST /jobs/{id}/release {reason}` (criterion 6): Plates go back to the Share."""
    if not isinstance(reason, str) or not reason.strip():
        raise ServiceError(400, "REASON_REQUIRED", "Say why you are dropping out")
    for _attempt in range(3):
        job = load_job(ports.store, job_id)
        authorize(user_id, membership, "JOB_RELEASE", job_resource(job))
        try:
            new = job_transition(job["state"], CANCELLED)
        except InvalidTransition as e:
            raise _invalid(e) from e
        share = ports.store.get(share_key(job["listingId"], job["shareId"])) or {}
        at = iso_utc(now)
        changes: list[Create | Update] = [
            Update(
                key=job_key(job["listingId"], job_id),
                expected_version=int(job["version"]),
                expect={"state": job["state"]},
                set={
                    "state": new,
                    "endedAt": at,
                    "endReason": reason.strip(),
                    **_job_index(job, new, at),
                },
            )
        ]
        unclaimed = int(share.get("platesUnclaimed") or 0)
        if share.get("state") == ACCEPTED:
            back = unclaimed + int(job["plates"])
            index, _ = _open_share_index(share, back)
            changes.append(
                Update(
                    key=share_key(job["listingId"], job["shareId"]),
                    expected_version=int(share["version"]),
                    set={"platesUnclaimed": back, **index},
                )
            )
            unclaimed = back
        try:
            ports.uow.commit(
                changes=changes,
                audit=[
                    AuditEntry.create(
                        listing_id=job["listingId"],
                        entity="JOB",
                        entity_id=job_id,
                        action="JOB_CANCELLED",
                        actor=actor,
                        rules_version=ports.rules.version,
                        from_state=job["state"],
                        to_state=new,
                        reason=reason.strip(),
                        snapshot={"plates": int(job["plates"]), "platesUnclaimed": unclaimed},
                        now=now,
                    )
                ],
                events=[
                    DomainEvent.create(
                        type="JobReleased",
                        listing_id=job["listingId"],
                        entity_id=job_id,
                        actor=actor,
                        data={
                            "shareId": job["shareId"],
                            "siteId": job["siteId"],
                            "orgId": job["orgId"],
                            "plates": int(job["plates"]),
                            "platesUnclaimed": unclaimed,
                            "reason": reason.strip(),
                        },
                        now=now,
                    )
                ],
            )
        except ConflictError:
            continue
        return {"jobId": job_id, "state": new, "platesUnclaimed": unclaimed}
    raise ServiceError(409, "VERSION_CONFLICT", "The Job changed meanwhile; try again")


# --- Views -----------------------------------------------------------------------------


def job_view(
    job: Mapping[str, Any],
    record: ListingRecord,
    site: Mapping[str, Any],
    *,
    viewer: str,
) -> dict[str, Any]:
    """Job detail. Exact pickup and Site location only to the Job's own Volunteer
    while the Job is active (D27); everyone else sees areas."""
    meta = record.meta
    pickup = meta.get("pickupAddress") or {}
    out: dict[str, Any] = {
        "jobId": job["jobId"],
        "shareId": job["shareId"],
        "listingId": job["listingId"],
        "siteId": job["siteId"],
        "state": job["state"],
        "plates": int(job["plates"]),
        "platesActual": job.get("platesActual"),
        "assignedAt": job.get("assignedAt"),
        "tripStartedAt": job.get("tripStartedAt"),
        "leg": tracking_leg(job),
        "expectedArrival": job.get("expectedArrival"),
        "arrivalCaution": bool(job.get("arrivalCaution")),
        "simulated": bool(job.get("simulated")),
        "pickupArea": pickup.get("area"),
        "siteArea": site.get("area"),
        "sensitive": bool(site.get("sensitive")),
        "verdict": meta.get("verdict"),
        "reasons": meta.get("reasons") or [],
        "safeUntil": meta.get("safeUntil"),
        "expired": bool(meta.get("expired")),
        "handedOverAt": job.get("handedOverAt"),
        "deliveredAt": job.get("deliveredAt"),
        "platesDelivered": job.get("platesDelivered"),
        "endReason": job.get("endReason"),
        # No outcome never counts as Served (D53).
        "siteOutcome": job.get("siteOutcome")
        or (NOT_RECORDED if job["state"] == DELIVERED else None),
        "platesServed": job.get("platesServed"),
        "outcomeReason": job.get("outcomeReason"),
        "version": job.get("version"),
    }
    if job.get("volunteerId") == viewer and job["state"] in ACTIVE_JOB_STATES:
        out["pickupAddress"] = dict(pickup)
        out["siteName"] = site.get("name")
        out["siteLocation"] = site.get("location")
    return out


def get_job(ports: JobsPorts, job_id: str, *, user_id: str, membership: Membership) -> dict:
    """`GET /jobs/{id}` for anyone on the Job (criterion 7)."""
    job = load_job(ports.store, job_id)
    record = _listing(ports.listings, job["listingId"])
    authorize(user_id, membership, "LISTING_VIEW", job_resource(job, record))
    out = job_view(job, record, ports.store.site(job["siteId"]) or {}, viewer=user_id)
    if job["state"] == ASSIGNED and job["volunteerId"] == user_id:
        out["split"] = split_view(ports, job)
    return out


def my_jobs(ports: JobsPorts, *, user_id: str, membership: Membership) -> dict[str, Any]:
    """`GET /volunteers/me/jobs`: own Jobs, newest first."""
    authorize(
        user_id,
        membership,
        "AVAILABILITY_TOGGLE",
        Resource(user_id=user_id, org_ids={membership.scope_id or ""}),
    )
    out = []
    for job in ports.store.volunteer_jobs(user_id):
        record = ports.listings.load(job["listingId"])
        if record is not None:
            view = job_view(job, record, ports.store.site(job["siteId"]) or {}, viewer=user_id)
            if job["state"] == ASSIGNED:
                view["split"] = split_view(ports, job)
            out.append(view)
    return {"items": out}


def share_summary(share: Mapping[str, Any], jobs: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Claimed x of y Plates and by how many Volunteers (user story 10)."""
    mine = [j for j in jobs if j.get("shareId") == share["shareId"]]
    p = share_progress(share, mine)
    return {
        "platesClaimed": p.claimed,
        "platesUnclaimed": p.unclaimed,
        "platesPickedUp": p.picked_up,
        "platesDelivered": p.delivered,
        "volunteers": p.volunteers,
        "completed": p.completed,
    }


# --- Volunteer alert loop (D88, D89; ADR 0005) -----------------------------------------


def _cancel_timer(timers: JobScheduler, name: str) -> None:
    try:
        timers.cancel(name)
    except Exception:
        log.exception("Job timer not cancelled", extra={"timer": name})


def alert_round(ports: JobsPorts, share_id: str, *, now: datetime) -> str:
    """Alert Available Volunteers of the Site's Org while Plates are unclaimed, then
    schedule the next round (criteria 1, 6). Stops once fully claimed or ended."""
    for _attempt in range(3):
        share = ports.store.entity(share_id)
        if share is None or not str(share.get("sk", "")).startswith("SHARE#"):
            return "GONE"
        unclaimed = int(share.get("platesUnclaimed") or 0)
        if share["state"] != ACCEPTED or unclaimed <= 0:
            _cancel_timer(ports.timers, alert_timer_name(share_id))
            return "STOPPED"
        record = _listing(ports.listings, share["listingId"])
        recipients = ports.store.available_volunteer_ids(share["orgId"])
        rounds = int(share.get("alertRounds") or 0) + 1
        at = iso_utc(now)
        actor = SYSTEM_ACTOR
        try:
            ports.uow.commit(
                changes=[
                    Update(
                        key=share_key(share["listingId"], share_id),
                        expected_version=int(share["version"]),
                        expect={"state": ACCEPTED, "platesUnclaimed": unclaimed},
                        set={"lastAlertAt": at, "alertRounds": rounds},
                    )
                ],
                audit=[
                    AuditEntry.create(
                        listing_id=share["listingId"],
                        entity="SHARE",
                        entity_id=share_id,
                        action="VOLUNTEERS_ALERTED",
                        actor=actor,
                        rules_version=ports.rules.version,
                        snapshot={
                            "platesUnclaimed": unclaimed,
                            "round": rounds,
                            "recipients": recipients,
                        },
                        now=now,
                    )
                ],
                events=[
                    DomainEvent.create(
                        type="ShareNeedsVolunteers",
                        listing_id=share["listingId"],
                        entity_id=share_id,
                        actor=actor,
                        data={
                            "siteId": share["siteId"],
                            "orgId": share["orgId"],
                            "platesUnclaimed": unclaimed,
                            "round": rounds,
                            "recipients": recipients,
                        },
                        now=now,
                    )
                ],
            )
        except ConflictError:
            continue  # a Claim or release landed meanwhile: re-read
        safe_until = datetime.fromisoformat(record.meta["safeUntil"])
        next_at = now + realert_wait(now, safe_until, ports.rules)
        try:
            ports.timers.schedule(
                alert_timer_name(share_id),
                next_at,
                {"kind": ALERT, "shareId": share_id, "listingId": share["listingId"]},
            )
        except Exception:
            log.exception("Re-alert not scheduled", extra={"shareId": share_id})
        return "ALERTED"
    return "RETRY_LATER"


def handle_job_timer(ports: JobsPorts, payload: Mapping[str, Any], *, now: datetime) -> str:
    """EventBridge Scheduler target for every Job timer kind."""
    kind = payload.get("kind")
    if kind == ALERT:
        return alert_round(ports, str(payload["shareId"]), now=now)
    if kind == HANDOVER_REMINDER:
        return handover_reminder(ports, str(payload["jobId"]), now=now)
    if kind == OUTCOME_REMINDER:
        return outcome_reminder(ports, str(payload["jobId"]), int(payload.get("n") or 0), now=now)
    log.warning("Unknown job timer", extra={"kind": kind})
    return "IGNORED"


# --- Start trip and Live Tracking (D27, D87, D89) --------------------------------------


def _job_event(job: Mapping[str, Any], type_: str, actor: Actor, now: datetime, **data: Any):
    return DomainEvent.create(
        type=type_,
        listing_id=job["listingId"],
        entity_id=job["jobId"],
        actor=actor,
        data={"shareId": job["shareId"], "siteId": job["siteId"], "orgId": job["orgId"], **data},
        now=now,
    )


def start_trip(
    ports: JobsPorts,
    job_id: str,
    *,
    user_id: str,
    membership: Membership,
    actor: Actor,
    now: datetime,
) -> dict[str, Any]:
    """`POST /jobs/{id}/start-trip`: Live Tracking on (D89). Repeating it changes nothing."""
    job = load_job(ports.store, job_id)
    authorize(user_id, membership, "TRIP_TRACK", job_resource(job))
    record = _listing(ports.listings, job["listingId"])
    site = ports.store.site(job["siteId"]) or {}
    if job["state"] != ASSIGNED:
        raise ServiceError(409, "INVALID_TRANSITION", f"Trip cannot start from {job['state']}")
    if job.get("tripStartedAt"):
        return job_view(job, record, site, viewer=user_id)
    at = iso_utc(now)
    try:
        ports.uow.commit(
            changes=[
                Update(
                    key=job_key(job["listingId"], job_id),
                    expected_version=int(job["version"]),
                    expect={"state": ASSIGNED},
                    set={"tripStartedAt": at},
                )
            ],
            audit=[
                AuditEntry.create(
                    listing_id=job["listingId"],
                    entity="JOB",
                    entity_id=job_id,
                    action="TRIP_STARTED",
                    actor=actor,
                    rules_version=ports.rules.version,
                    now=now,
                )
            ],
            events=[_job_event(job, "TripStarted", actor, now)],
        )
    except ConflictError as e:
        raise ServiceError(409, "VERSION_CONFLICT", "The Job changed meanwhile; try again") from e
    fresh = {**job, "tripStartedAt": at, "version": int(job["version"]) + 1}
    return job_view(fresh, record, site, viewer=user_id)


def _bad_positions(code: str = "INVALID") -> ServiceError:
    return ServiceError(
        400,
        "VALIDATION_FAILED",
        "positions must be 1–50 of {lat, lng, at}",
        {"fields": [{"field": "positions", "code": code}]},
    )


def _number(v: Any) -> bool:
    return isinstance(v, int | float) and not isinstance(v, bool)


def parse_positions(body: Mapping[str, Any]) -> list[Position]:
    raw = body.get("positions")
    if not isinstance(raw, list) or not 1 <= len(raw) <= 50:
        raise _bad_positions()
    out = []
    for p in raw:
        if not isinstance(p, Mapping):
            raise _bad_positions()
        lat, lng, at, acc = p.get("lat"), p.get("lng"), p.get("at"), p.get("accuracyM")
        if not (_number(lat) and _number(lng) and -90 <= lat <= 90 and -180 <= lng <= 180):
            raise _bad_positions("OUT_OF_RANGE")
        if acc is not None and not _number(acc):
            raise _bad_positions()
        try:
            moment = datetime.fromisoformat(str(at).replace("Z", "+00:00"))
        except ValueError:
            raise _bad_positions() from None
        if moment.tzinfo is None:
            raise _bad_positions()
        out.append(Position(float(lat), float(lng), iso_utc(moment), acc))
    return sorted(out, key=lambda q: q.at)


def _point(p: Mapping[str, Any] | None) -> tuple[float, float] | None:
    if not p or p.get("lat") is None or p.get("lng") is None:
        return None
    return (float(p["lat"]), float(p["lng"]))


def _expected_arrival(
    ports: JobsPorts,
    job: Mapping[str, Any],
    record: ListingRecord,
    leg: str,
    pos: Position,
    now: datetime,
) -> datetime | None:
    """now + route from the live position (to pickup, then on to the Site) (D87)."""
    if ports.travel is None:
        return None
    pickup = _point(record.meta.get("pickupAddress"))
    site = _point((ports.store.site(job["siteId"]) or {}).get("location"))
    if pickup is None or site is None:
        return None
    vehicle = str(job.get("vehicle") or "SCOOTER")
    here = (pos.lat, pos.lng)
    key = f"{job['jobId']}@{pos.lat:.4f},{pos.lng:.4f}"  # moving origin: no stale cache hits
    if leg == "PICKUP":
        to_pickup = ports.travel.legs(key, here, {"pickup": pickup}, vehicle=vehicle).legs["pickup"]
        onward = ports.travel.legs(job["listingId"], pickup, {"site": site}, vehicle=vehicle)
        minutes = to_pickup.minutes + onward.legs["site"].minutes
    else:
        minutes = ports.travel.legs(key, here, {"site": site}, vehicle=vehicle).legs["site"].minutes
    return now + timedelta(minutes=minutes)


def post_positions(
    ports: JobsPorts,
    job_id: str,
    *,
    user_id: str,
    membership: Membership,
    body: Mapping[str, Any],
    now: datetime,
) -> dict[str, Any]:
    """`POST /jobs/{id}/positions` (criteria 8, 17): only the Job's Volunteer, only while a
    leg is tracked. The simulator calls this same endpoint (D39)."""
    positions = parse_positions(body)
    job = load_job(ports.store, job_id)
    authorize(user_id, membership, "TRIP_TRACK", job_resource(job))
    leg = tracking_leg(job)
    if leg is None:
        raise ServiceError(409, "TRACKING_OFF", "Tap Start trip first; tracking stops at Hand-over")
    ports.tracker.update(str(job.get("trackerDeviceId") or f"JOB#{job_id}"), positions)
    latest = positions[-1]
    fields: dict[str, Any] = {
        "lastPosition": {
            "lat": latest.lat,
            "lng": latest.lng,
            "accuracyM": latest.accuracy_m,
            "at": latest.at,
        },
        "simulated": body.get("simulated") is True,
    }
    record = _listing(ports.listings, job["listingId"])
    last = job.get("arrivalComputedAt")
    expected = None
    if arrival_due(datetime.fromisoformat(last) if last else None, now, ports.rules):
        expected = _expected_arrival(ports, job, record, leg, latest, now)
        if expected is not None:
            fields["expectedArrival"] = iso_utc(expected)
            fields["arrivalComputedAt"] = iso_utc(now)
    caution = (
        expected is not None
        and ports.serve_buffer is not None
        and not job.get("arrivalCaution")
        and arrival_caution(
            expected, datetime.fromisoformat(record.meta["safeUntil"]), ports.serve_buffer
        )
    )
    if caution:
        _send_arrival_caution(ports, job, fields, expected, now)
    else:
        ports.store.set_fields(job_key(job["listingId"], job_id), fields)
    _position_pushed(ports, job)
    return {
        "accepted": len(positions),
        "leg": leg,
        "expectedArrival": fields.get("expectedArrival", job.get("expectedArrival")),
    }


def _position_pushed(ports: JobsPorts, job: Mapping[str, Any]) -> None:
    """Ids only (D27: screens refetch); best effort, screens poll every 5 s otherwise."""
    if ports.live is None:
        return
    try:
        live_updates.fan_out(
            {"type": "PositionUpdated", "listingId": job["listingId"], "entityId": job["jobId"]},
            ports.live,
        )
    except Exception:
        log.exception("Position push failed", extra={"jobId": job["jobId"]})


def _send_arrival_caution(
    ports: JobsPorts,
    job: Mapping[str, Any],
    fields: dict[str, Any],
    expected: datetime,
    now: datetime,
) -> None:
    """One Caution alert for everyone on the Listing when arrival slips past the buffer."""
    try:
        ports.uow.commit(
            changes=[
                Update(
                    key=job_key(job["listingId"], job["jobId"]),
                    expected_version=int(job["version"]),
                    set={**fields, "arrivalCaution": True},
                )
            ],
            audit=[
                AuditEntry.create(
                    listing_id=job["listingId"],
                    entity="JOB",
                    entity_id=job["jobId"],
                    action="ARRIVAL_CAUTION",
                    actor=SYSTEM_ACTOR,
                    rules_version=ports.rules.version,
                    snapshot={"expectedArrival": iso_utc(expected)},
                    now=now,
                )
            ],
            events=[
                _job_event(
                    job, "JobArrivalCaution", SYSTEM_ACTOR, now, expectedArrival=iso_utc(expected)
                )
            ],
        )
    except ConflictError:
        ports.store.set_fields(job_key(job["listingId"], job["jobId"]), fields)


def tracking_view(
    job: Mapping[str, Any],
    record: ListingRecord,
    site: Mapping[str, Any],
    *,
    membership: Membership,
    user_id: str,
    rules: JobRules,
    now: datetime,
) -> dict[str, Any]:
    """Job summary plus the live position only for watchers of the current leg (D27)."""
    out = job_view(job, record, site, viewer=user_id)
    pos = job.get("lastPosition")
    if pos and may_watch(membership.role, tracking_leg(job)):
        seen = datetime.fromisoformat(str(pos["at"]).replace("Z", "+00:00"))
        out["position"] = {
            "lat": pos["lat"],
            "lng": pos["lng"],
            "at": pos["at"],
            "stale": now - seen > rules.tracking_stale,
        }
    return out


def get_position(
    ports: JobsPorts, job_id: str, *, user_id: str, membership: Membership, now: datetime
) -> dict[str, Any]:
    """`GET /jobs/{id}/position` (criterion 9)."""
    job = load_job(ports.store, job_id)
    record = _listing(ports.listings, job["listingId"])
    authorize(user_id, membership, "LISTING_VIEW", job_resource(job, record))
    site = ports.store.site(job["siteId"]) or {}
    return tracking_view(
        job, record, site, membership=membership, user_id=user_id, rules=ports.rules, now=now
    )


def listing_jobs(
    ports: JobsPorts, listing_id: str, *, user_id: str, membership: Membership, now: datetime
) -> dict[str, Any]:
    """`GET /listings/{id}/jobs`: the Donor's tracking view (and Admins')."""
    record = _listing(ports.listings, listing_id)
    jobs = ports.store.jobs(listing_id)
    authorize(
        user_id,
        membership,
        "LISTING_VIEW",
        Resource(
            donor_id=record.meta.get("donorId"),
            org_ids={j["orgId"] for j in jobs},
        ),
    )
    items = [
        tracking_view(
            j,
            record,
            ports.store.site(j["siteId"]) or {},
            membership=membership,
            user_id=user_id,
            rules=ports.rules,
            now=now,
        )
        for j in jobs
        if j["state"] != CANCELLED
    ]
    return {"items": items}


def site_jobs(
    ports: JobsPorts, site_id: str, *, user_id: str, membership: Membership, now: datetime
) -> dict[str, Any]:
    """`GET /sites/{siteId}/jobs`: Jobs coming to a Site (Site In-charge, Org Admin)."""
    site = ports.store.site(site_id)
    if site is None:
        raise ServiceError(404, "NOT_FOUND", "Site not found")
    authorize(
        user_id, membership, "LISTING_VIEW", Resource(site_ids={site_id}, org_ids={site["orgId"]})
    )
    items = []
    for job in ports.store.site_jobs(site_id):
        if job["state"] == CANCELLED:
            continue
        record = ports.listings.load(job["listingId"])
        if record is None:
            continue
        view = tracking_view(
            job, record, site, membership=membership, user_id=user_id, rules=ports.rules, now=now
        )
        if job["state"] == HANDED_OVER:
            view["handoverNoPhotoReason"] = job.get("handoverNoPhotoReason")
            if job.get("handoverKey") and ports.media is not None:
                view["handoverPhotoUrl"] = ports.media.presign_get(job["handoverKey"])
        items.append(view)
    return {"items": items}


# --- Pickup Checklist and Decision (D6, D10, D85, D89) ---------------------------------


def _verdict(meta: Mapping[str, Any]) -> VerdictSnapshot:
    return VerdictSnapshot(
        verdict=str(meta.get("verdict")),
        safe_until=datetime.fromisoformat(meta["safeUntil"]),
        rules_version=str(meta.get("rulesVersion")),
        expired=bool(meta.get("expired")),
    )


def _validation(field_name: str, code: str, message: str) -> ServiceError:
    return ServiceError(
        400, "VALIDATION_FAILED", message, {"fields": [{"field": field_name, "code": code}]}
    )


def _actual_plates(value: Any, plates: int, rejecting: bool) -> int | None:
    if value is None and rejecting:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= plates:
        raise _validation("platesActual", "OUT_OF_RANGE", f"platesActual must be 1–{plates}")
    return value


def _reassess(ports: JobsPorts, listing_id: str, holding_state: Any, actor: Actor, now: datetime):
    """Reassessment at pickup (food-safety `reassess`): Safe-until only moves earlier."""
    from annasetu.services.food_safety import reassess_listing

    if not isinstance(holding_state, str) or not holding_state:
        raise _validation("holdingState", "REQUIRED", "Choose the Holding State")
    if ports.safety_rules is None:
        raise RuntimeError("JobsPorts.safety_rules is required for pickup")
    clock = getattr(ports.matching, "clock", None) or _NoClock()
    return reassess_listing(
        ports.uow,
        ports.listings,
        clock,
        listing_id,
        holding_state=holding_state,
        actor=actor,
        now=now,
        rules=ports.safety_rules,
    )


class _NoClock:
    """No Scheduler configured (local): Spoilage Clock alerts are not rescheduled."""

    def schedule(self, listing_id: str, alerts: Any, safe_until: datetime) -> list[str]:
        return []

    def cancel(self, listing_id: str) -> None:
        return None


def other_volunteers(jobs: Sequence[Mapping[str, Any]], job_id: str) -> list[str]:
    return sorted(
        {j["volunteerId"] for j in jobs if j["jobId"] != job_id and j["state"] in ACTIVE_JOB_STATES}
    )


def pickup(
    ports: JobsPorts,
    job_id: str,
    *,
    user_id: str,
    membership: Membership,
    actor: Actor,
    body: Mapping[str, Any],
    now: datetime,
) -> dict[str, Any]:
    """`POST /jobs/{id}/pickup` (criteria 10, 11, 13): checklist + Holding State +
    actual Plates + Decision. A "No" adds a Caution Reason; it never blocks."""
    job = load_job(ports.store, job_id)
    authorize(user_id, membership, "PICKUP_DECIDE", job_resource(job))
    decision, reason = body.get("decision"), body.get("reason")
    new = REJECTED_AT_PICKUP if decision == REJECT else PICKED_UP
    try:
        job_transition(job["state"], new)
        reasons = evaluate_checklist(body.get("checklist") or {})
    except InvalidTransition as e:
        raise _invalid(e) from e
    except ChecklistError as e:
        raise _validation("checklist", "REQUIRED", str(e)) from e
    if decision == REJECT and not str(reason or "").strip():
        raise ServiceError(400, "REASON_REQUIRED", "A reject needs a Reason")
    actual = _actual_plates(body.get("platesActual"), int(job["plates"]), decision == REJECT)
    if decision != REJECT and _split(ports, job).duty:
        raise ServiceError(
            422, "SPLIT_PROOF_REQUIRED", "Divide the dish and upload Split Proof first"
        )
    reassessed = _reassess(ports, job["listingId"], body.get("holdingState"), actor, now)
    record = _listing(ports.listings, job["listingId"])  # fresh Verdict after Reassessment
    try:
        made = record_decision(
            step="PICKUP",
            listing_id=job["listingId"],
            entity="JOB",
            entity_id=job_id,
            actor=actor,
            decision=decision,
            reason=reason,
            snapshot=_verdict(record.meta),
            now=now,
        )
    except DecisionError as e:
        raise ServiceError(422 if e.code == "ACCEPT_REQUIRED" else 400, e.code, str(e)) from e
    at = iso_utc(now)
    checklist = {k: bool((body.get("checklist") or {})[k]) for k in body["checklist"]}
    fields: dict[str, Any] = {
        "state": new,
        "checklist": checklist,
        "checklistReasons": [r.to_dict() for r in reasons],
        "holdingState": body["holdingState"],
        **_job_index(job, new, at),
    }
    if actual is not None:
        fields["platesActual"] = actual
    if new == PICKED_UP:
        fields["pickedUpAt"] = at
    else:
        fields["endedAt"] = at
        fields["endReason"] = str(reason).strip()
    others = other_volunteers(ports.store.jobs(job["listingId"]), job_id)
    action = "JOB_PICKED_UP" if new == PICKED_UP else "JOB_REJECTED_AT_PICKUP"
    event_type = "JobPickedUp" if new == PICKED_UP else "JobRejectedAtPickup"
    data: dict[str, Any] = {
        "volunteerId": job["volunteerId"],
        "platesActual": actual,
        "checklistReasons": fields["checklistReasons"],
        "caution": bool(reasons),
        "safeUntil": record.meta.get("safeUntil"),
    }
    if new == REJECTED_AT_PICKUP:
        data["checkCarefully"] = others  # `job.checkCarefully` to the other Volunteers
    try:
        ports.uow.commit(
            changes=[
                Update(
                    key=job_key(job["listingId"], job_id),
                    expected_version=int(job["version"]),
                    expect={"state": job["state"]},
                    set=fields,
                )
            ],
            audit=[
                AuditEntry.create(
                    listing_id=job["listingId"],
                    entity="JOB",
                    entity_id=job_id,
                    action=action,
                    actor=actor,
                    rules_version=ports.rules.version,
                    from_state=job["state"],
                    to_state=new,
                    reason=fields.get("endReason"),
                    snapshot={
                        "checklist": checklist,
                        "checklistReasons": fields["checklistReasons"],
                        "holdingState": body["holdingState"],
                        "platesActual": actual,
                        "safeUntilShortened": reassessed.shortened,
                    },
                    now=now,
                ),
                made.audit,
            ],
            events=[_job_event(job, event_type, actor, now, **data), made.event],
        )
    except ConflictError as e:
        raise ServiceError(409, "VERSION_CONFLICT", "The Job changed meanwhile; try again") from e
    if new == REJECTED_AT_PICKUP:
        close_if_done(ports, job["listingId"], now=now)
    fresh = {**job, **fields, "version": int(job["version"]) + 1}
    out = job_view(fresh, record, ports.store.site(job["siteId"]) or {}, viewer=user_id)
    out["checklistReasons"] = fields["checklistReasons"]
    out["safeUntilShortened"] = reassessed.shortened
    return out


# --- Share Completed / Listing Closed (D75) --------------------------------------------


def close_if_done(ports: JobsPorts, listing_id: str, *, now: datetime) -> str | None:
    """After a Job ends: Shares whose Jobs all ended become Completed; once every Share and
    Job ended the Listing is Closed and its Spoilage Clock alerts are cancelled."""
    from annasetu.services import matching

    for _attempt in range(3):
        record = _listing(ports.listings, listing_id)
        shares, jobs = ports.store.shares(listing_id), ports.store.jobs(listing_id)
        at = iso_utc(now)
        changes: list[Create | Update] = []
        audit: list[AuditEntry] = []
        events: list[DomainEvent] = []
        tallies = []
        for sh in shares:
            state = sh["state"]
            if state == ACCEPTED and share_progress(sh, jobs).completed:
                state = share_transition(ACCEPTED, COMPLETED)
                changes.append(
                    Update(
                        key=share_key(listing_id, sh["shareId"]),
                        expected_version=int(sh["version"]),
                        expect={"state": ACCEPTED},
                        set={
                            "state": COMPLETED,
                            "completedAt": at,
                            "gsi2sk": f"SHARE#{COMPLETED}#{at}",
                        },
                        remove=["gsi4pk", "gsi4sk"],
                    )
                )
                audit.append(
                    AuditEntry.create(
                        listing_id=listing_id,
                        entity="SHARE",
                        entity_id=sh["shareId"],
                        action="SHARE_COMPLETED",
                        actor=SYSTEM_ACTOR,
                        rules_version=ports.rules.version,
                        from_state=ACCEPTED,
                        to_state=COMPLETED,
                        now=now,
                    )
                )
                events.append(
                    DomainEvent.create(
                        type="ShareCompleted",
                        listing_id=listing_id,
                        entity_id=sh["shareId"],
                        actor=SYSTEM_ACTOR,
                        data={"siteId": sh["siteId"], "orgId": sh["orgId"]},
                        now=now,
                    )
                )
            tallies.append(ShareTally(state, int(sh.get("platesAccepted") or 0)))
        state = listing_state(
            int(record.meta["plates"]),
            tallies,
            [j["state"] for j in jobs],
            int(record.meta.get("discardedPlates") or 0),
        )
        closing = state == LISTING_CLOSED and record.meta.get("state") != LISTING_CLOSED
        if closing:
            changes.append(
                Update(
                    key=listing_key(listing_id),
                    expected_version=record.version,
                    set={
                        "state": LISTING_CLOSED,
                        "closedAt": at,
                        "gsi1sk": f"LST#{LISTING_CLOSED}#{record.meta.get('createdAt', '')}",
                    },
                )
            )
            audit.append(
                AuditEntry.create(
                    listing_id=listing_id,
                    entity="LISTING",
                    entity_id=listing_id,
                    action="LISTING_CLOSED",
                    actor=SYSTEM_ACTOR,
                    rules_version=ports.rules.version,
                    from_state=record.meta.get("state"),
                    to_state=LISTING_CLOSED,
                    now=now,
                )
            )
            events.append(
                DomainEvent.create(
                    type="ListingClosed",
                    listing_id=listing_id,
                    entity_id=listing_id,
                    actor=SYSTEM_ACTOR,
                    data={},
                    now=now,
                )
            )
        if not changes:
            return None
        try:
            ports.uow.commit(changes=changes, audit=audit, events=events)
        except ConflictError:
            continue
        if closing and ports.matching is not None:
            matching.cancel_clock(ports.matching, listing_id)
        return state
    log.warning("Listing close skipped after conflicts", extra={"listingId": listing_id})
    return None


# --- Split Proof (D74, D79, D89) -------------------------------------------------------

PHOTO_TYPES = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
JOB_PHOTO_KINDS = {"SPLIT_PROOF": "PICKUP_DECIDE", "HANDOVER": "HAND_OVER"}


def _split(ports: JobsPorts, job: Mapping[str, Any]):
    record = _listing(ports.listings, job["listingId"])
    return split_duty(
        record.dishes,
        ports.store.shares(job["listingId"]),
        ports.store.jobs(job["listingId"]),
        job["jobId"],
    )


def split_view(ports: JobsPorts, job: Mapping[str, Any]) -> dict[str, Any] | None:
    """What the pickup screen shows: duty, this Share's part, and the proof once taken."""
    d = _split(ports, job)
    if not d.applies:
        return None
    out: dict[str, Any] = {
        "duty": d.duty and job["jobId"] != d.done_by,
        "dishIds": list(d.dish_ids),
        "dishNames": {
            str(x.get("dishId")): x.get("name")
            for x in _listing(ports.listings, job["listingId"]).dishes
            if str(x.get("dishId")) in d.dish_ids
        },
        "myRatios": dict(d.my_ratios),
        "ratios": {k: dict(v) for k, v in d.ratios.items()},
        "doneBy": d.done_by,
    }
    if d.done_by:
        proof = ports.store.job(d.done_by) or {}
        out["cannotPhotographReason"] = proof.get("cannotPhotographReason")
        if proof.get("splitProofKey") and ports.media is not None:
            out["proofUrl"] = ports.media.presign_get(proof["splitProofKey"])
    return out


def create_job_upload(
    ports: JobsPorts,
    *,
    user_id: str,
    membership: Membership,
    body: Mapping[str, Any],
    now: datetime,
) -> dict[str, Any]:
    """`POST /uploads {kind: SPLIT_PROOF|HANDOVER, jobId, contentType}`: presigned PUT."""
    kind = body.get("kind")
    ext = PHOTO_TYPES.get(str(body.get("contentType", "")))
    if kind not in JOB_PHOTO_KINDS or ext is None:
        raise _validation(
            "contentType" if kind in JOB_PHOTO_KINDS else "kind", "UNKNOWN_VALUE", "Bad photo"
        )
    job = load_job(ports.store, str(body.get("jobId") or ""))
    authorize(user_id, membership, JOB_PHOTO_KINDS[kind], job_resource(job))
    if job["state"] not in ACTIVE_JOB_STATES:
        raise ServiceError(409, "INVALID_TRANSITION", "This Job has ended")
    key = f"jobs/{job['jobId']}/{kind}/{new_ulid(now_ms=epoch_ms(now))}.{ext}"
    return {
        "key": key,
        "url": ports.media.presign_put(key, body["contentType"]),
        "expiresAt": iso_utc(now + timedelta(minutes=5)),
    }


def _uploaded(ports: JobsPorts, job_id: str, kind: str, key: Any) -> str:
    if not isinstance(key, str) or not key.startswith(f"jobs/{job_id}/{kind}/"):
        raise _validation("photoKey", "INVALID", "Upload the photo first")
    if ports.media is not None and not ports.media.size(key):
        raise _validation("photoKey", "NOT_UPLOADED", "The photo did not arrive; try again")
    return key


def split_proof(
    ports: JobsPorts,
    job_id: str,
    *,
    user_id: str,
    membership: Membership,
    actor: Actor,
    body: Mapping[str, Any],
    now: datetime,
) -> dict[str, Any]:
    """`POST /jobs/{id}/split-proof {photoKey | cannotPhotograph}` (criterion 12). A record
    step, not a safety block; camera failure notifies the Org Admin (D89)."""
    job = load_job(ports.store, job_id)
    authorize(user_id, membership, "PICKUP_DECIDE", job_resource(job))
    if job["state"] != ASSIGNED:
        raise ServiceError(409, "INVALID_TRANSITION", "Split Proof is taken at pickup")
    d = _split(ports, job)
    if not d.duty:
        raise ServiceError(409, "SPLIT_NOT_NEEDED", "No split needed, or already done")
    cannot = body.get("cannotPhotograph")
    if isinstance(cannot, str) and cannot.strip():
        fields: dict[str, Any] = {"cannotPhotographReason": cannot.strip()[:200]}
        action, event_type = "SPLIT_PROOF_SKIPPED", "SplitProofSkipped"
        data: dict[str, Any] = {"reason": fields["cannotPhotographReason"], "notifyOrgAdmin": True}
    else:
        fields = {"splitProofKey": _uploaded(ports, job_id, "SPLIT_PROOF", body.get("photoKey"))}
        action, event_type = "SPLIT_PROOF_UPLOADED", "SplitProofUploaded"
        data = {"photoKey": fields["splitProofKey"]}
    data["ratios"] = {k: dict(v) for k, v in d.ratios.items()}
    data["otherVolunteers"] = other_volunteers(ports.store.jobs(job["listingId"]), job_id)
    fields["splitAt"] = iso_utc(now)
    try:
        ports.uow.commit(
            changes=[
                Update(
                    key=job_key(job["listingId"], job_id),
                    expected_version=int(job["version"]),
                    expect={"state": ASSIGNED},
                    set=fields,
                )
            ],
            audit=[
                AuditEntry.create(
                    listing_id=job["listingId"],
                    entity="JOB",
                    entity_id=job_id,
                    action=action,
                    actor=actor,
                    rules_version=ports.rules.version,
                    reason=fields.get("cannotPhotographReason"),
                    snapshot={"ratios": data["ratios"], "photoKey": fields.get("splitProofKey")},
                    now=now,
                )
            ],
            events=[_job_event(job, event_type, actor, now, **data)],
        )
    except ConflictError as e:
        raise ServiceError(409, "VERSION_CONFLICT", "The Job changed meanwhile; try again") from e
    return {"jobId": job_id, **fields}


# --- Org Admin active Jobs map (D27, D92) ----------------------------------------------


def org_active_jobs(
    ports: JobsPorts, org_id: str, *, user_id: str, membership: Membership, now: datetime
) -> dict[str, Any]:
    """`GET /orgs/{orgId}/active-jobs`: own Sites and their active Jobs with each Volunteer's
    leg, position and Expected Arrival. Filtered server-side to the caller's Organization."""
    authorize(user_id, membership, "ORG_JOBS_VIEW", Resource(org_ids={org_id}))
    sites = ports.store.org_sites(org_id)
    items = []
    for site in sites:
        for job in ports.store.active_site_jobs(site["siteId"], sorted(ACTIVE_JOB_STATES)):
            record = ports.listings.load(job["listingId"])
            if record is None or job.get("orgId") != org_id:
                continue
            items.append(
                tracking_view(
                    job,
                    record,
                    site,
                    membership=membership,
                    user_id=user_id,
                    rules=ports.rules,
                    now=now,
                )
            )
    return {
        "sites": [
            {
                "siteId": x["siteId"],
                "name": x.get("name"),
                "area": x.get("area"),
                "location": x.get("location"),
            }
            for x in sites
        ],
        "items": items,
    }


# --- Hand-over, Delivery Decision, discard (D46, D75, D89) -----------------------------

HANDOVER_REMINDER = "HANDOVER_REMINDER"


def handover_timer_name(job_id: str) -> str:
    return f"handover-{job_id}"


def _move_job(
    ports: JobsPorts,
    job: Mapping[str, Any],
    new: str,
    *,
    actor: Actor,
    now: datetime,
    action: str,
    event_type: str,
    fields: Mapping[str, Any],
    data: Mapping[str, Any],
    reason: str | None = None,
    extra_audit: Sequence[AuditEntry] = (),
    extra_events: Sequence[DomainEvent] = (),
) -> dict[str, Any]:
    """One Job transition: state + index, Audit entry and event in one commit (criterion 18).
    Ending the Job closes its Share and Listing when everything ended."""
    try:
        job_transition(job["state"], new)
    except InvalidTransition as e:
        raise _invalid(e) from e
    at = iso_utc(now)
    sets = {"state": new, **_job_index(job, new, at), **fields}
    if new in ENDED_JOB_STATES:
        sets["endedAt"] = at
        if reason:
            sets["endReason"] = reason
    try:
        ports.uow.commit(
            changes=[
                Update(
                    key=job_key(job["listingId"], job["jobId"]),
                    expected_version=int(job["version"]),
                    expect={"state": job["state"]},
                    set=sets,
                )
            ],
            audit=[
                AuditEntry.create(
                    listing_id=job["listingId"],
                    entity="JOB",
                    entity_id=job["jobId"],
                    action=action,
                    actor=actor,
                    rules_version=ports.rules.version,
                    from_state=job["state"],
                    to_state=new,
                    reason=reason,
                    snapshot=dict(data) or None,
                    now=now,
                ),
                *extra_audit,
            ],
            events=[
                _job_event(job, event_type, actor, now, volunteerId=job["volunteerId"], **data),
                *extra_events,
            ],
        )
    except ConflictError as e:
        raise ServiceError(409, "VERSION_CONFLICT", "The Job changed meanwhile; try again") from e
    if new in ENDED_JOB_STATES:
        _cancel_timer(ports.timers, handover_timer_name(job["jobId"]))
        close_if_done(ports, job["listingId"], now=now)
    return {**job, **sets, "version": int(job["version"]) + 1}


def _reason(body: Mapping[str, Any], *, required: bool, key: str = "reason") -> str | None:
    text = str(body.get(key) or "").strip()
    if required and not text:
        raise ServiceError(400, "REASON_REQUIRED", "Give a Reason")
    if len(text) > MAX_REASON_CHARS:
        raise _validation(key, "TOO_LONG", f"Reason is at most {MAX_REASON_CHARS} characters")
    return text or None


def _delivered_plates(job: Mapping[str, Any]) -> int:
    return int(job.get("platesActual") or job["plates"])


def handover(
    ports: JobsPorts,
    job_id: str,
    *,
    user_id: str,
    membership: Membership,
    actor: Actor,
    body: Mapping[str, Any],
    now: datetime,
) -> dict[str, Any]:
    """`POST /jobs/{id}/handover {photoKey | cannotPhotograph}` (criterion 14): Handed Over,
    Live Tracking stops, the Site In-charge is reminded once after 10 min (D89)."""
    job = load_job(ports.store, job_id)
    authorize(user_id, membership, "HAND_OVER", job_resource(job))
    if job["state"] != PICKED_UP:
        raise ServiceError(409, "INVALID_TRANSITION", f"Hand-over cannot follow {job['state']}")
    cannot = _reason(body, required=False, key="cannotPhotograph")
    fields: dict[str, Any] = {"handedOverAt": iso_utc(now)}
    if cannot:
        fields["handoverNoPhotoReason"] = cannot
    else:
        fields["handoverKey"] = _uploaded(ports, job_id, "HANDOVER", body.get("photoKey"))
    data = {"plates": _delivered_plates(job), "photo": "handoverKey" in fields}
    fresh = _move_job(
        ports,
        job,
        HANDED_OVER,
        actor=actor,
        now=now,
        action="JOB_HANDED_OVER",
        event_type="JobHandedOver",
        fields=fields,
        data=data,
        reason=fields.get("handoverNoPhotoReason"),
    )
    try:
        ports.timers.schedule(
            handover_timer_name(job_id),
            now + ports.rules.handover_remind_after,
            {"kind": HANDOVER_REMINDER, "jobId": job_id, "listingId": job["listingId"]},
        )
    except Exception:
        log.exception("Hand-over reminder not scheduled", extra={"jobId": job_id})
    record = _listing(ports.listings, job["listingId"])
    return job_view(fresh, record, ports.store.site(job["siteId"]) or {}, viewer=user_id)


def handover_reminder(ports: JobsPorts, job_id: str, *, now: datetime) -> str:
    """Hand-over +10 min: one reminder to the Site In-charge if still not confirmed."""
    job = ports.store.job(job_id)
    if job is None or job["state"] != HANDED_OVER or job.get("handoverRemindedAt"):
        return "SKIPPED"
    try:
        ports.uow.commit(
            changes=[
                Update(
                    key=job_key(job["listingId"], job_id),
                    expected_version=int(job["version"]),
                    expect={"state": HANDED_OVER},
                    set={"handoverRemindedAt": iso_utc(now)},
                )
            ],
            audit=[
                AuditEntry.create(
                    listing_id=job["listingId"],
                    entity="JOB",
                    entity_id=job_id,
                    action="HANDOVER_REMINDER_SENT",
                    actor=SYSTEM_ACTOR,
                    rules_version=ports.rules.version,
                    now=now,
                )
            ],
            events=[_job_event(job, "HandoverNotConfirmed", SYSTEM_ACTOR, now)],
        )
    except ConflictError:
        return "SKIPPED"  # confirmed or discarded meanwhile
    return "REMINDED"


def _meal_service_slot(site: Mapping[str, Any], now: datetime) -> dict[str, Any]:
    """Which Meal Service the food counts for: in progress at Delivery, else next (D92)."""
    from annasetu.domain.meal_service import meal_service_at, parse_meal_services

    slot = meal_service_at(parse_meal_services(site.get("mealServices")), now)
    if slot is None:
        return {}
    return {"mealServiceId": slot.meal_service.meal_service_id, "mealServiceDate": str(slot.date)}


def confirm_delivery(
    ports: JobsPorts,
    job_id: str,
    *,
    user_id: str,
    membership: Membership,
    actor: Actor,
    body: Mapping[str, Any],
    now: datetime,
) -> dict[str, Any]:
    """`POST /jobs/{id}/confirm-delivery {decision?, reason?}` (criterion 15): the Site
    In-charge's Decision. Accept → Delivered (counts actual Plates as Meals Served);
    reject → Discarded. Expired food needs "I accept" + Reason (D89)."""
    job = load_job(ports.store, job_id)
    record = _listing(ports.listings, job["listingId"])
    authorize(user_id, membership, "DELIVERY_CONFIRM", job_resource(job, record))
    if job["state"] != HANDED_OVER:
        raise ServiceError(409, "INVALID_TRANSITION", f"Nothing to confirm in {job['state']}")
    decision = body.get("decision")
    try:
        made = record_decision(
            step="DELIVERY",
            listing_id=job["listingId"],
            entity="JOB",
            entity_id=job_id,
            actor=actor,
            decision=decision,
            reason=body.get("reason"),
            snapshot=_verdict(record.meta),
            now=now,
        )
    except DecisionError as e:
        raise ServiceError(422 if e.code == "ACCEPT_REQUIRED" else 400, e.code, str(e)) from e
    site = ports.store.site(job["siteId"]) or {}
    plates = _delivered_plates(job)
    if decision == REJECT:
        reason = str(body["reason"]).strip()
        new, action, event_type = DISCARDED, "JOB_DISCARDED", "JobDiscarded"
        fields: dict[str, Any] = {"discardedBy": "SITE"}
        data: dict[str, Any] = {"plates": plates, "by": "SITE", "reason": reason}
    else:
        reason = None
        new, action, event_type = DELIVERED, "JOB_DELIVERED", "JobDelivered"
        fields = {"deliveredAt": iso_utc(now), "platesDelivered": plates}
        fields.update(_meal_service_slot(site, now))
        data = {"plates": plates, **{k: fields[k] for k in fields if k.startswith("mealService")}}
    fresh = _move_job(
        ports,
        job,
        new,
        actor=actor,
        now=now,
        action=action,
        event_type=event_type,
        fields=fields,
        data=data,
        reason=reason,
        extra_audit=[made.audit],
        extra_events=[made.event],
    )
    if new == DELIVERED:
        schedule_outcome_reminders(ports, fresh, record, now=now)
    return job_view(fresh, record, site, viewer=user_id)


# --- Site Outcome and reminders (D53, D89; criterion 16) -------------------------------

OUTCOME_REMINDER = "OUTCOME_REMINDER"
NOT_RECORDED = "NOT_RECORDED"


def outcome_timer_name(job_id: str, n: int) -> str:
    return f"outcome-{job_id}-{n}"


def schedule_outcome_reminders(
    ports: JobsPorts, job: Mapping[str, Any], record: ListingRecord, *, now: datetime
) -> None:
    """Reminders at Safe-until and 09:00 IST next day; each checks state before sending."""
    safe_until = datetime.fromisoformat(record.meta["safeUntil"])
    for n, at in enumerate(outcome_reminder_times(now, safe_until, ports.rules), start=1):
        payload = {"kind": OUTCOME_REMINDER, "jobId": job["jobId"], "listingId": job["listingId"]}
        try:
            ports.timers.schedule(outcome_timer_name(job["jobId"], n), at, {**payload, "n": n})
        except Exception:
            log.exception("Outcome reminder not scheduled", extra={"jobId": job["jobId"]})


def outcome_reminder(ports: JobsPorts, job_id: str, n: int, *, now: datetime) -> str:
    job = ports.store.job(job_id)
    if job is None or job["state"] != DELIVERED or job.get("siteOutcome"):
        return "SKIPPED"
    try:
        ports.uow.commit(
            changes=[
                Update(
                    key=job_key(job["listingId"], job_id),
                    expected_version=int(job["version"]),
                    expect={"state": DELIVERED},
                    set={"outcomeRemindersSent": int(job.get("outcomeRemindersSent") or 0) + 1},
                )
            ],
            audit=[
                AuditEntry.create(
                    listing_id=job["listingId"],
                    entity="JOB",
                    entity_id=job_id,
                    action="SITE_OUTCOME_REMINDER_SENT",
                    actor=SYSTEM_ACTOR,
                    rules_version=ports.rules.version,
                    snapshot={"n": n},
                    now=now,
                )
            ],
            events=[_job_event(job, "SiteOutcomeReminder", SYSTEM_ACTOR, now, n=n)],
        )
    except ConflictError:
        return "SKIPPED"  # recorded meanwhile
    return "REMINDED"


def record_site_outcome(
    ports: JobsPorts,
    job_id: str,
    *,
    user_id: str,
    membership: Membership,
    actor: Actor,
    body: Mapping[str, Any],
    now: datetime,
) -> dict[str, Any]:
    """`POST /jobs/{id}/site-outcome {outcome, platesServed?, reason?}`: once, after Delivery.
    Only this counts as Served (D53); the Job stays Delivered."""
    job = load_job(ports.store, job_id)
    record = _listing(ports.listings, job["listingId"])
    authorize(user_id, membership, "DELIVERY_CONFIRM", job_resource(job, record))
    if job["state"] != DELIVERED:
        raise ServiceError(409, "INVALID_TRANSITION", "Record the outcome after Delivery")
    if job.get("siteOutcome"):
        raise ServiceError(409, "OUTCOME_ALREADY_RECORDED", "The outcome is already recorded")
    try:
        o = site_outcome(body, int(job.get("platesDelivered") or _delivered_plates(job)))
    except OutcomeError as e:
        if e.code == "REASON_REQUIRED":
            raise ServiceError(400, e.code, str(e)) from e
        raise _validation(e.field, e.code, str(e)) from e
    fields: dict[str, Any] = {
        "siteOutcome": o.outcome,
        "platesServed": o.plates_served,
        "platesOutcomeDiscarded": o.plates_discarded,
        "outcomeAt": iso_utc(now),
    }
    if o.reason:
        fields["outcomeReason"] = o.reason
    data = {
        "outcome": o.outcome,
        "platesServed": o.plates_served,
        "platesDiscarded": o.plates_discarded,
        "reason": o.reason,
    }
    try:
        ports.uow.commit(
            changes=[
                Update(
                    key=job_key(job["listingId"], job_id),
                    expected_version=int(job["version"]),
                    expect={"state": DELIVERED},
                    set=fields,
                )
            ],
            audit=[
                AuditEntry.create(
                    listing_id=job["listingId"],
                    entity="JOB",
                    entity_id=job_id,
                    action="SITE_OUTCOME_RECORDED",
                    actor=actor,
                    rules_version=ports.rules.version,
                    reason=o.reason,
                    snapshot=data,
                    now=now,
                )
            ],
            events=[_job_event(job, "SiteOutcomeRecorded", actor, now, **data)],
        )
    except ConflictError as e:
        raise ServiceError(409, "VERSION_CONFLICT", "The Job changed meanwhile; try again") from e
    for n in range(1, MAX_OUTCOME_REMINDERS + 1):
        _cancel_timer(ports.timers, outcome_timer_name(job_id, n))
    fresh = {**job, **fields, "version": int(job["version"]) + 1}
    return job_view(fresh, record, ports.store.site(job["siteId"]) or {}, viewer=user_id)


def discard(
    ports: JobsPorts,
    job_id: str,
    *,
    user_id: str,
    membership: Membership,
    actor: Actor,
    body: Mapping[str, Any],
    now: datetime,
) -> dict[str, Any]:
    """`POST /jobs/{id}/discard {reason}`: the Volunteer discards in transit (Picked Up).
    On arrival the Site In-charge rejects via `confirm-delivery`, so a Decision is recorded."""
    job = load_job(ports.store, job_id)
    record = _listing(ports.listings, job["listingId"])
    authorize(user_id, membership, "JOB_DISCARD", job_resource(job, record))
    if job["state"] != PICKED_UP:
        raise ServiceError(409, "INVALID_TRANSITION", f"Cannot discard in {job['state']}")
    reason = _reason(body, required=True)
    by = "VOLUNTEER"
    fresh = _move_job(
        ports,
        job,
        DISCARDED,
        actor=actor,
        now=now,
        action="JOB_DISCARDED",
        event_type="JobDiscarded",
        fields={"discardedBy": by},
        data={"plates": _delivered_plates(job), "by": by, "reason": reason},
        reason=reason,
    )
    return job_view(fresh, record, ports.store.site(job["siteId"]) or {}, viewer=user_id)
