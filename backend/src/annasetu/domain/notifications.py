"""Who hears about each domain event, on which channels, and what closes it.

Notifications spec, recipients table v1 (D6, D27, D61, D88, D90, D92). This is the
only place recipients are decided. Pure: the Notifier loads a `ListingContext`
and hands it in.

- Action-needed alerts go in-app + email + push; everything else is in-app only.
- A notification with a `close_key` closes when an event that `closes()` maps to
  that key and type arrives (D34: "Done by {who}").
- The person who caused an event is not told about it.
- Templates get only ids, counts and times: never an address or personal data (D27).
"""

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any

from annasetu.domain.events import DomainEvent

IN_APP, EMAIL, PUSH = "inApp", "email", "push"
ALL_CHANNELS = frozenset({IN_APP, EMAIL, PUSH})
IN_APP_ONLY = frozenset({IN_APP})

DONOR, SITE_INCHARGE, VOLUNTEER = "DONOR", "SITE_INCHARGE", "VOLUNTEER"
ORG_ADMIN, PLATFORM_ADMIN = "ORG_ADMIN", "PLATFORM_ADMIN"

_LIVE_SHARES = frozenset({"OFFERED", "ACCEPTED", "COMPLETED"})
_ACTIVE_JOBS = frozenset({"ASSIGNED", "PICKED_UP", "HANDED_OVER"})
_LEFT_DONOR = frozenset({"PICKED_UP", "HANDED_OVER", "DELIVERED", "DISCARDED"})
_AT_SITE = frozenset({"HANDED_OVER", "DELIVERED"})


@dataclass(frozen=True)
class ShareCtx:
    site_id: str
    org_id: str
    state: str
    plates_unclaimed: int = 0


@dataclass(frozen=True)
class JobCtx:
    share_id: str
    volunteer_id: str
    state: str


@dataclass(frozen=True)
class ListingContext:
    """What the Notifier knows about one Listing and the people on it."""

    listing_id: str | None
    donor_id: str | None
    donor_users: tuple[str, ...]
    shares: Mapping[str, ShareCtx]
    jobs: Mapping[str, JobCtx]
    site_incharges: Mapping[str, tuple[str, ...]]
    org_admins: Mapping[str, tuple[str, ...]]
    platform_admins: tuple[str, ...]


@dataclass(frozen=True)
class Person:
    user_id: str
    role: str
    scope_id: str | None


@dataclass(frozen=True)
class Recipient:
    user_id: str
    role: str
    scope_id: str | None
    type: str
    action_needed: bool
    dedupe_key: str
    deep_link: str
    close_key: str | None = None
    closes_on: tuple[str, ...] = ()
    params: Mapping[str, Any] = field(default_factory=lambda: MappingProxyType({}))

    @property
    def channels(self) -> frozenset[str]:
        return ALL_CHANNELS if self.action_needed else IN_APP_ONLY


# --- People on a Listing ----------------------------------------------------------


def _donor(ctx: ListingContext) -> list[Person]:
    return [Person(u, DONOR, ctx.donor_id) for u in ctx.donor_users]


def _incharges(ctx: ListingContext, site_id: str | None) -> list[Person]:
    return [Person(u, SITE_INCHARGE, site_id) for u in ctx.site_incharges.get(site_id or "", ())]


def _admins(ctx: ListingContext, org_id: str | None) -> list[Person]:
    return [Person(u, ORG_ADMIN, org_id) for u in ctx.org_admins.get(org_id or "", ())]


def _volunteer(ctx: ListingContext, user_id: str, share_id: str | None) -> Person:
    share = ctx.shares.get(share_id or "")
    return Person(user_id, VOLUNTEER, share.org_id if share else None)


def _live_shares(ctx: ListingContext) -> dict[str, ShareCtx]:
    return {k: s for k, s in ctx.shares.items() if s.state in _LIVE_SHARES}


def _active_jobs(ctx: ListingContext) -> dict[str, JobCtx]:
    return {k: j for k, j in ctx.jobs.items() if j.state in _ACTIVE_JOBS}


def _listing_people(ctx: ListingContext, *, admins: bool) -> list[Person]:
    """Donor, live Shares' Site In-charges, active Jobs' Volunteers (+ those Orgs' admins)."""
    shares = _live_shares(ctx)
    people = _donor(ctx)
    for s in shares.values():
        people += _incharges(ctx, s.site_id)
    for j in _active_jobs(ctx).values():
        people.append(_volunteer(ctx, j.volunteer_id, j.share_id))
    if admins:
        for org in sorted({s.org_id for s in shares.values()}):
            people += _admins(ctx, org)
    return people


def current_holders(ctx: ListingContext) -> list[Person]:
    """Who holds the food now (D6): Donor until pickup, Volunteer in transit, then Site."""
    jobs = list(ctx.jobs.values())
    donor_holds = (
        not any(j.state in _LEFT_DONOR for j in jobs)
        or any(j.state == "ASSIGNED" for j in jobs)
        or any(
            s.state in ("OFFERED", "ACCEPTED") and s.plates_unclaimed > 0
            for s in ctx.shares.values()
        )
    )
    holders = _donor(ctx) if donor_holds else []
    for j in jobs:
        if j.state == "PICKED_UP":
            holders.append(_volunteer(ctx, j.volunteer_id, j.share_id))
        elif j.state in _AT_SITE:
            share = ctx.shares.get(j.share_id)
            holders += _incharges(ctx, share.site_id if share else None)
    return _unique(holders)


def _unique(people: Iterable[Person]) -> list[Person]:
    seen: dict[str, Person] = {}
    for p in people:
        seen.setdefault(p.user_id, p)
    return list(seen.values())


# --- Close rules -------------------------------------------------------------------

_OFFER_TYPES = ("OFFER_NEW", "OFFER_REMINDER")
_OFFER_CLOSERS = (
    "ShareAccepted",
    "ShareRejected",
    "ShareTimedOut",
    "ShareCancelled",
    "ShareWithdrawn",
)
_VOLUNTEER_TYPES = ("SHARE_NEEDS_VOLUNTEERS", "SHARE_REALERT")
_VOLUNTEER_CLOSERS = ("JobAssigned", "ShareCancelled", "ShareWithdrawn")
_EXHAUSTED_CLOSERS = ("ShareOffered", "RemainderDiscarded", "ListingWithdrawn", "ListingClosed")
_CLOCK_TYPES = ("CLOCK_15", "CLOCK_PASSED")
_LISTING_END = ("ListingClosed", "ListingWithdrawn")
_HANDOVER_CLOSERS = ("JobDelivered", "JobDiscarded")


def closes(event: DomainEvent) -> list[tuple[str, tuple[str, ...]]]:
    """`(close_key, notification types)` pairs this event closes."""
    t, d = event.type, event.data
    out: list[tuple[str, tuple[str, ...]]] = []
    if t in _OFFER_CLOSERS:
        out.append((f"SHARE#{event.entity_id}", _OFFER_TYPES))
    if t in ("ShareCancelled", "ShareWithdrawn"):
        out.append((f"SHARE#{event.entity_id}", _VOLUNTEER_TYPES))
    if t == "JobAssigned" and int(d.get("platesUnclaimed", 1) or 0) <= 0:
        out.append((f"SHARE#{d.get('shareId')}", _VOLUNTEER_TYPES))
    if t in _EXHAUSTED_CLOSERS:
        out.append((f"LST#{event.listing_id}", ("MATCHING_EXHAUSTED",)))
    if t in _LISTING_END:
        out.append((f"LST#{event.listing_id}", _CLOCK_TYPES))
    if t in _HANDOVER_CLOSERS:
        out.append((f"JOB#{event.entity_id}", ("HANDOVER_NOT_CONFIRMED",)))
    if t == "SiteOutcomeRecorded":
        out.append((f"JOB#{event.entity_id}", ("SITE_OUTCOME_REMINDER",)))
    return _merge(out)


def _merge(pairs: list[tuple[str, tuple[str, ...]]]) -> list[tuple[str, tuple[str, ...]]]:
    merged: dict[str, tuple[str, ...]] = {}
    for key, types in pairs:
        merged[key] = merged.get(key, ()) + tuple(x for x in types if x not in merged.get(key, ()))
    return list(merged.items())


_CLOSE_RULES: Mapping[str, tuple[str, tuple[str, ...]]] = MappingProxyType(
    {
        "OFFER_NEW": ("SHARE", _OFFER_CLOSERS),
        "OFFER_REMINDER": ("SHARE", _OFFER_CLOSERS),
        "SHARE_NEEDS_VOLUNTEERS": ("SHARE", _VOLUNTEER_CLOSERS),
        "SHARE_REALERT": ("SHARE", _VOLUNTEER_CLOSERS),
        "MATCHING_EXHAUSTED": ("LST", _EXHAUSTED_CLOSERS),
        "CLOCK_15": ("LST", _LISTING_END),
        "CLOCK_PASSED": ("LST", _LISTING_END),
        "HANDOVER_NOT_CONFIRMED": ("JOB", _HANDOVER_CLOSERS),
        "SITE_OUTCOME_REMINDER": ("JOB", ("SiteOutcomeRecorded",)),
    }
)


# --- Recipients table --------------------------------------------------------------


def deep_link(person: Person, type_: str, listing_id: str | None) -> str:
    """Screen + role to open (D76); ticket notifications 06 consumes `?role=`."""
    role = f"{person.role}:{person.scope_id}" if person.scope_id else person.role
    if person.role == DONOR:
        path = f"/list/{listing_id}" if listing_id else "/list"
    elif person.role == SITE_INCHARGE:
        path = "/offers" if type_ in _OFFER_TYPES else "/site"
    elif person.role == PLATFORM_ADMIN:
        path = "/admin"
    else:
        path = "/jobs"
    return f"{path}?role={role}"


@dataclass(frozen=True)
class _Row:
    type: str
    people: list[Person]
    action: Callable[[Person], bool] = lambda _p: False
    dedupe_entity: str | None = None


def _rows(event: DomainEvent, ctx: ListingContext) -> list[_Row]:
    t, d, eid = event.type, event.data, event.entity_id
    share_id = eid if t.startswith("Share") or t == "OfferReminder" else d.get("shareId")
    share = ctx.shares.get(share_id or "")
    site_id = d.get("siteId") or (share.site_id if share else None)
    org_id = d.get("orgId") or (share.org_id if share else None)
    job = ctx.jobs.get(eid or "")
    job_vol = d.get("volunteerId") or (job.volunteer_id if job else None)
    yes: Callable[[Person], bool] = lambda _p: True  # noqa: E731

    def share_vols() -> list[Person]:
        return [
            _volunteer(ctx, j.volunteer_id, j.share_id)
            for j in _active_jobs(ctx).values()
            if j.share_id == share_id
        ]

    def vol(user: str | None) -> list[Person]:
        return [_volunteer(ctx, user, share_id)] if user else []

    def other_vols() -> list[Person]:
        return [
            _volunteer(ctx, j.volunteer_id, j.share_id)
            for k, j in _active_jobs(ctx).items()
            if k != eid
        ]

    si, oa, donor = _incharges(ctx, site_id), _admins(ctx, org_id), _donor(ctx)

    if t == "ShareOffered":
        return [_Row("OFFER_NEW", si, yes)]
    if t == "OfferReminder":
        return [_Row("OFFER_REMINDER", si, yes)]
    if t in ("ShareAccepted", "ShareRejected", "ShareTimedOut", "ShareCancelled"):
        name = {"ShareTimedOut": "SHARE_TIMED_OUT"}.get(t, "SHARE_" + t[5:].upper())
        return [_Row(name, donor + si + share_vols() + oa)]
    if t == "MatchingExhausted":
        return [_Row("MATCHING_EXHAUSTED", donor, yes, dedupe_entity=event.event_id)]
    if t == "ShareNeedsVolunteers":
        people = [Person(u, VOLUNTEER, org_id) for u in d.get("recipients") or ()]
        rnd = int(d.get("round") or 1)
        if rnd <= 1:
            return [_Row("SHARE_NEEDS_VOLUNTEERS", people, yes)]
        return [_Row("SHARE_REALERT", people, dedupe_entity=f"{eid}#{rnd}")]
    if t in ("JobAssigned", "JobReleased"):
        return [_Row(f"JOB_{t[3:].upper()}", donor + si + oa, dedupe_entity=event.event_id)]
    if t == "DecisionMade":
        entity = str(d.get("auditEntryId") or event.event_id)
        rows = [_Row("DECISION", _listing_people(ctx, admins=True), dedupe_entity=entity)]
        if d.get("notifyPlatformAdmin"):
            pas = [Person(u, PLATFORM_ADMIN, None) for u in ctx.platform_admins]
            rows.append(_Row("DECISION", pas, yes, dedupe_entity=entity))
        return rows
    if t == "ClockAlert":
        kind = str(d.get("kind") or "")
        holders = {p.user_id for p in current_holders(ctx)}
        urgent: Callable[[Person], bool] = lambda p: kind in _CLOCK_TYPES and p.user_id in holders  # noqa: E731
        return [_Row(kind, _listing_people(ctx, admins=False), urgent)]
    if t == "ListingReassessed" and d.get("shortened"):
        people = _listing_people(ctx, admins=False)
        return [_Row("SAFE_UNTIL_SHORTENED", people, dedupe_entity=event.event_id)]
    if t == "JobArrivalCaution":
        return [_Row("ARRIVAL_CAUTION", donor + si + vol(job_vol), dedupe_entity=event.event_id)]
    if t in ("JobPickedUp", "JobRejectedAtPickup"):
        name = "JOB_PICKED_UP" if t == "JobPickedUp" else "JOB_REJECTED_AT_PICKUP"
        return [_Row(name, donor + si + other_vols() + oa)]
    if t == "SplitProofUploaded":
        later = [_volunteer(ctx, u, share_id) for u in d.get("otherVolunteers") or ()]
        return [_Row("SPLIT_PROOF_UPLOADED", donor + si + later + oa)]
    if t == "SplitProofSkipped":
        return [_Row("SPLIT_PROOF_FAILED", oa, yes)]
    if t == "JobHandedOver":
        return [_Row("JOB_HANDED_OVER", donor + si)]
    if t == "HandoverNotConfirmed":
        return [_Row("HANDOVER_NOT_CONFIRMED", si, yes)]
    if t == "JobDelivered":
        return [_Row("JOB_DELIVERED", donor + vol(job_vol) + oa)]
    if t == "JobDiscarded":
        return [_Row("JOB_DISCARDED", donor + si + vol(job_vol) + oa)]
    if t == "HeadcountMissing":  # in-app only (D90); one per Meal Service per day
        entity = f"{eid}#{d.get('date')}#{d.get('mealServiceId')}"
        return [_Row("HEADCOUNT_REMINDER", si, dedupe_entity=entity)]
    if t == "SiteOutcomeReminder":
        return [_Row("SITE_OUTCOME_REMINDER", si, dedupe_entity=f"{eid}#{d.get('n')}")]
    return []


_PARAM_KEYS = (
    "plates",
    "platesAccepted",
    "platesUnclaimed",
    "replyBy",
    "safeUntil",
    "kind",
    "decision",  # free-text Reasons stay out: may hold personal data (D27)
    "verdict",
    "expired",
    "round",
    "n",
    "mealServiceName",
    "startsAt",
)


def recipients(event: DomainEvent, ctx: ListingContext) -> list[Recipient]:
    """One `Recipient` per person for this event (deduped by user, first row wins)."""
    params = MappingProxyType({k: event.data[k] for k in _PARAM_KEYS if k in event.data})
    out: dict[str, Recipient] = {}
    for row in _rows(event, ctx):
        scope, closers = _CLOSE_RULES.get(row.type, (None, ()))
        close_key = None
        if scope == "LST":
            close_key = f"LST#{event.listing_id}"
        elif scope == "SHARE":
            close_key = f"SHARE#{event.entity_id}"
        elif scope == "JOB":
            close_key = f"JOB#{event.entity_id}"
        entity = row.dedupe_entity or event.entity_id
        for p in row.people:
            if p.user_id == event.actor.user_id:
                continue
            action = row.action(p)
            prev = out.get(p.user_id)
            if prev and (prev.action_needed or not action):
                continue
            out[p.user_id] = Recipient(
                user_id=p.user_id,
                role=p.role,
                scope_id=p.scope_id,
                type=row.type,
                action_needed=action,
                dedupe_key=f"{row.type}#{entity}#{p.user_id}",
                deep_link=deep_link(p, row.type, event.listing_id),
                close_key=close_key,
                closes_on=closers,
                params=params,
            )
    return list(out.values())
