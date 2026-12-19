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
from datetime import datetime
from typing import Any

from annasetu.adapters.job_scheduler import JobScheduler, NoJobScheduler
from annasetu.adapters.job_store import JobStore, job_key
from annasetu.adapters.listing_store import ListingRecord, ListingStore
from annasetu.adapters.matching_store import share_key
from annasetu.adapters.unit_of_work import ConflictError, Create, UnitOfWork, Update
from annasetu.domain.audit import SYSTEM_ACTOR, Actor, AuditEntry
from annasetu.domain.events import DomainEvent
from annasetu.domain.ids import new_ulid
from annasetu.domain.jobs import (
    ACTIVE_JOB_STATES,
    ASSIGNED,
    CANCELLED,
    ClaimError,
    InvalidTransition,
    JobRules,
    claim,
    job_transition,
    realert_wait,
    share_progress,
)
from annasetu.domain.matching import ACCEPTED
from annasetu.domain.permissions import Membership, Resource
from annasetu.domain.timefmt import epoch_ms, iso_utc
from annasetu.services.accounts import authorize
from annasetu.services.errors import ServiceError


@dataclass(frozen=True)
class JobsPorts:
    uow: UnitOfWork
    listings: ListingStore
    store: JobStore
    rules: JobRules
    timers: JobScheduler = field(default_factory=NoJobScheduler)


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


def _require_claimable(store: JobStore, membership: Membership, user_id: str) -> None:
    profile = _profile(store, membership, user_id)
    if not profile.get("trainingCompletedAt"):
        raise ServiceError(403, "TRAINING_REQUIRED", "Finish the hygiene training first (D20)")
    if not profile.get("available"):
        raise ServiceError(403, "NOT_AVAILABLE", "Turn on Availability to Claim")
    if any(j["state"] in ACTIVE_JOB_STATES for j in store.volunteer_jobs(user_id)):
        raise ServiceError(409, "ACTIVE_JOB_EXISTS", "Finish your current Job first (D74)")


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
        _require_claimable(ports.store, membership, user_id)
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
        "pickupArea": pickup.get("area"),
        "siteArea": site.get("area"),
        "sensitive": bool(site.get("sensitive")),
        "verdict": meta.get("verdict"),
        "reasons": meta.get("reasons") or [],
        "safeUntil": meta.get("safeUntil"),
        "expired": bool(meta.get("expired")),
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
    return job_view(job, record, ports.store.site(job["siteId"]) or {}, viewer=user_id)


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
            out.append(job_view(job, record, ports.store.site(job["siteId"]) or {}, viewer=user_id))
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
    log.warning("Unknown job timer", extra={"kind": kind})
    return "IGNORED"
