"""Matching and Offers use cases (matching-offers spec, D74, D87, D88, ADR 0004).

A planning round loads the Listing and candidate Sites, runs the pure
`candidates → score → plan_shares`, and writes each Share as Offered with its
Audit entry and `ShareOffered` event in one transaction. Offer timers
(reminder, timeout) are scheduled after the commit; a scheduling failure is
logged and never undoes the Offer.
"""

import logging
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Any

from annasetu.adapters.clock_scheduler import ClockScheduler
from annasetu.adapters.listing_store import ListingRecord, ListingStore, listing_key
from annasetu.adapters.matching_store import MatchingStore, share_key
from annasetu.adapters.offer_scheduler import OfferScheduler
from annasetu.adapters.travel import TravelTimes
from annasetu.adapters.unit_of_work import ConflictError, Create, UnitOfWork, Update
from annasetu.domain.audit import SYSTEM_ACTOR, Actor, AuditEntry
from annasetu.domain.decision import ACCEPT, VerdictSnapshot, record_decision
from annasetu.domain.events import DomainEvent
from annasetu.domain.ids import new_ulid
from annasetu.domain.matching import (
    ACCEPTED,
    CANCELLED,
    LISTING_CLOSED,
    LISTING_MATCHED,
    LISTING_OPEN,
    LISTING_PARTLY_MATCHED,
    LISTING_WITHDRAWN,
    OFFERED,
    PLACED_SHARE_STATES,
    REJECTED,
    TIMED_OUT,
    WITHDRAWN,
    FoodToMatch,
    HeadcountRecord,
    MatchDish,
    MatchRules,
    PlannedShare,
    ShareTally,
    SiteSnapshot,
    candidates,
    listing_state,
    plan_shares,
    reply_window,
    score,
    share_transition,
)
from annasetu.domain.meal_service import IST, MealService
from annasetu.domain.permissions import Membership, Resource
from annasetu.domain.timefmt import epoch_ms, iso_utc
from annasetu.services.accounts import authorize
from annasetu.services.errors import ServiceError

log = logging.getLogger(__name__)

MATCHABLE_STATES = (LISTING_OPEN, LISTING_PARTLY_MATCHED)


@dataclass(frozen=True)
class MatchingPorts:
    """Adapters a planning round needs."""

    uow: UnitOfWork
    listings: ListingStore
    store: MatchingStore
    travel: TravelTimes
    offers: OfferScheduler
    rules: MatchRules
    clock: ClockScheduler | None = None  # Spoilage Clock alerts, cancelled on Closed/Withdrawn


def _dt(value: Any) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


def _hhmm(value: str) -> time:
    return time.fromisoformat(value)


def _meal_services(site: Mapping[str, Any]) -> tuple[MealService, ...]:
    return tuple(
        MealService(m["mealServiceId"], m.get("name", ""), _hhmm(m["start"]), _hhmm(m["end"]))
        for m in site.get("mealServices") or ()
    )


def load_sites(
    store: MatchingStore, city: str, now: datetime, rules: MatchRules
) -> tuple[list[SiteSnapshot], dict[str, tuple[float, float]]]:
    """Site snapshots (Headcounts of the fairness window, load) and their locations."""
    raw = store.sites(city)
    statuses = store.org_statuses(s["orgId"] for s in raw)
    today = now.astimezone(IST).date()
    since = today - timedelta(days=rules.fairness_days)
    volunteers: dict[str, int] = {}
    snapshots, locations = [], {}
    for s in raw:
        headcounts, recent = {}, 0
        for h in store.headcounts(s["siteId"], since.isoformat()):
            _, day, ms_id = h["sk"].split("#", 2)
            received = int(h.get("platesReceived") or 0)
            hc = h.get("headcount")
            headcounts[(date.fromisoformat(day), ms_id)] = HeadcountRecord(
                None if hc is None else int(hc), received
            )
            if date.fromisoformat(day) < today:
                recent += received
        org = s["orgId"]
        if org not in volunteers:
            volunteers[org] = store.available_volunteers(org)
        snapshots.append(
            SiteSnapshot(
                site_id=s["siteId"],
                org_id=org,
                verified=statuses.get(org) == "VERIFIED",
                active=s.get("active", True) is not False,
                diets=frozenset(s.get("diets") or ()),
                can_reheat=bool(s.get("canReheat")),
                capacity=int(s.get("capacity") or 0),
                meal_services=_meal_services(s),
                offers_paused_until=_dt(s.get("offersPausedUntil")),
                headcounts=headcounts,
                volunteers_available=volunteers[org],
                plates_recent=recent,
                reliability=float(s.get("reliabilityScore") or 0),
            )
        )
        loc = s.get("location") or {}
        if "lat" in loc and "lng" in loc:
            locations[s["siteId"]] = (float(loc["lat"]), float(loc["lng"]))
    return snapshots, locations


def _dish_id(d: Mapping[str, Any]) -> str:
    return d.get("dishId") or d["sk"].removeprefix("DISH#")


def food_to_match(record: ListingRecord) -> FoodToMatch:
    meta = record.meta
    default_holding = meta.get("holdingState")
    return FoodToMatch(
        listing_id=record.listing_id,
        plates=int(meta["plates"]),
        safe_until=datetime.fromisoformat(meta["safeUntil"]),
        needs_reheat=any(
            (d.get("holdingState") or default_holding) == "CHILLED" for d in record.dishes
        ),
        dishes=tuple(
            MatchDish(_dish_id(d), d.get("diet") or "VEG", bool(d.get("indivisible")))
            for d in sorted(record.dishes, key=_dish_id)
        ),
    )


def _share_item(
    p: PlannedShare,
    *,
    share_id: str,
    listing_id: str,
    now: datetime,
    reply_by: datetime,
    rules: MatchRules,
    round_no: int,
    parent_share_id: str | None,
) -> dict[str, Any]:
    offered_at = iso_utc(now)
    return {
        "shareId": share_id,
        "listingId": listing_id,
        "siteId": p.site_id,
        "orgId": p.org_id,
        "parentShareId": parent_share_id,
        "state": OFFERED,
        "platesOffered": p.plates,
        "platesAccepted": None,
        "dishes": [
            {"dishId": d.dish_id, "ratio": d.ratio, "indivisible": d.indivisible} for d in p.dishes
        ],
        "matchScore": p.score,
        "matchFactors": dict(p.factors),
        "matchReason": dict(p.match_reason),
        "reasonCodes": [r.code for r in p.reasons],
        "matchRulesVersion": rules.version,
        "caution": p.caution,
        "isTopUp": p.is_top_up,
        "mealServiceId": p.meal_service_id,
        "mealServiceDate": p.meal_service_date.isoformat() if p.meal_service_date else None,
        "expectedArrival": iso_utc(p.expected_arrival),
        "round": round_no,
        "offeredAt": offered_at,
        "replyBy": iso_utc(reply_by),
        "gsi2pk": f"SITE#{p.site_id}",
        "gsi2sk": f"SHARE#{OFFERED}#{offered_at}",
        "gsi7pk": f"ENTITY#{share_id}",
        "gsi7sk": "META",
    }


@dataclass(frozen=True)
class RoundResult:
    share_ids: tuple[str, ...]
    unplaced: int
    exhausted: bool


def plan_round(
    ports: MatchingPorts,
    record: ListingRecord,
    plates_to_place: int,
    *,
    now: datetime,
    actor: Actor = SYSTEM_ACTOR,
    excluded_site_ids: Collection[str] = (),
    radius_km: float | None = None,
    dish_fractions: Mapping[str, float] | None = None,
    parent_share_id: str | None = None,
    is_top_up: bool = False,
    listing_set: Mapping[str, Any] | None = None,
    only_site_ids: Collection[str] | None = None,
    announce_empty: bool = True,
    extra_changes: Sequence[Update | Create] = (),
    extra_audit: Sequence[AuditEntry] = (),
    extra_events: Sequence[DomainEvent] = (),
) -> RoundResult:
    """One planning round: Offers for `plates_to_place`, or `MatchingExhausted`.

    `only_site_ids` limits the round to those Sites (Top-up). With
    `announce_empty` False an empty plan writes nothing.
    """
    rules, meta, listing_id = ports.rules, record.meta, record.listing_id
    food = food_to_match(record)
    pickup = meta.get("pickupAddress") or {}
    sites, locations = load_sites(ports.store, pickup.get("city") or rules.default_city, now, rules)
    travel = {}
    if "lat" in pickup and "lng" in pickup:
        origin = (float(pickup["lat"]), float(pickup["lng"]))
        travel = dict(ports.travel.legs(listing_id, origin, locations).legs)
    ranked = score(
        candidates(
            food,
            sites,
            travel,
            now,
            rules,
            radius_km=radius_km,
            excluded_site_ids=set(excluded_site_ids) | set(meta.get("excludedSiteIds") or ()),
        ),
        rules,
    )
    if only_site_ids is not None:
        ranked = [r for r in ranked if r.candidate.site.site_id in only_site_ids]
    plan = plan_shares(
        food, ranked, plates_to_place, rules, dish_fractions=dish_fractions, is_top_up=is_top_up
    )
    window = reply_window(now, food.safe_until, rules)
    reply_by = now + window
    round_no = int((meta.get("matching") or {}).get("round") or 0) + 1
    exhausted = not plan.shares
    if exhausted and not announce_empty:
        return RoundResult((), plates_to_place, False)
    matching = {
        "round": round_no,
        "lastRoundAt": iso_utc(now),
        "status": "EXHAUSTED" if exhausted else "OFFERING",
        "unplacedPlates": plates_to_place if exhausted else plan.remainder,
        "remainderAction": "DONOR_DECIDES" if exhausted else plan.remainder_action,
    }
    changes: list[Update | Create] = [
        Update(
            key=listing_key(listing_id),
            expected_version=record.version,
            set={"matching": matching, **(listing_set or {})},
        ),
        *extra_changes,
    ]
    audit, events, share_ids = list(extra_audit), list(extra_events), []
    for p in plan.shares:
        share_id = new_ulid(now_ms=epoch_ms(now))
        share_ids.append(share_id)
        item = _share_item(
            p,
            share_id=share_id,
            listing_id=listing_id,
            now=now,
            reply_by=reply_by,
            rules=rules,
            round_no=round_no,
            parent_share_id=parent_share_id,
        )
        changes.append(Create(key=share_key(listing_id, share_id), item=item))
        audit.append(
            AuditEntry.create(
                listing_id=listing_id,
                entity="SHARE",
                entity_id=share_id,
                action="SHARE_OFFERED",
                actor=actor,
                rules_version=rules.version,
                to_state=OFFERED,
                snapshot={
                    "siteId": p.site_id,
                    "plates": p.plates,
                    "matchScore": p.score,
                    "matchFactors": dict(p.factors),
                    "matchReason": dict(p.match_reason),
                    "caution": p.caution,
                    "isTopUp": p.is_top_up,
                    "replyBy": iso_utc(reply_by),
                    "matchRulesVersion": rules.version,
                    "safetyRulesVersion": meta.get("rulesVersion"),
                },
                now=now,
            )
        )
        events.append(
            DomainEvent.create(
                type="ShareOffered",
                listing_id=listing_id,
                entity_id=share_id,
                actor=actor,
                data={
                    "siteId": p.site_id,
                    "orgId": p.org_id,
                    "plates": p.plates,
                    "replyBy": iso_utc(reply_by),
                    "caution": p.caution,
                    "isTopUp": p.is_top_up,
                },
                now=now,
            )
        )
    if exhausted:
        audit.append(
            AuditEntry.create(
                listing_id=listing_id,
                entity="LISTING",
                entity_id=listing_id,
                action="MATCHING_EXHAUSTED",
                actor=actor,
                rules_version=rules.version,
                snapshot={"plates": plates_to_place, "matchRulesVersion": rules.version},
                now=now,
            )
        )
        events.append(
            DomainEvent.create(
                type="MatchingExhausted",
                listing_id=listing_id,
                entity_id=listing_id,
                actor=actor,
                data={"plates": plates_to_place, "donorId": meta.get("donorId")},
                now=now,
            )
        )
    ports.uow.commit(changes=changes, audit=audit, events=events)
    for share_id in share_ids:
        try:
            ports.offers.schedule(
                share_id, listing_id, remind_at=now + window / 2, reply_by=reply_by
            )
        except Exception:
            log.exception("Offer timers not scheduled", extra={"shareId": share_id})
    return RoundResult(tuple(share_ids), matching["unplacedPlates"], exhausted)


def start_matching(ports: MatchingPorts, listing_id: str, *, now: datetime) -> str:
    """`ListingConfirmed` consumer: the first planning round. Safe to redeliver."""
    record = ports.listings.load(listing_id)
    if record is None or record.meta.get("state") not in MATCHABLE_STATES:
        return "SKIPPED_INACTIVE"
    if (record.meta.get("matching") or {}).get("round"):
        return "SKIPPED_STARTED"
    result = plan_round(ports, record, int(record.meta["plates"]), now=now)
    return "EXHAUSTED" if result.exhausted else "OFFERED"


# --- Site In-charge: inbox and accept ------------------------------------------------


def _site(store: MatchingStore, site_id: str) -> dict[str, Any]:
    site = store.entity(site_id)
    if site is None or not str(site.get("sk", "")).startswith("SITE#"):
        raise ServiceError(404, "NOT_FOUND", "Site not found")
    return site


def offer_view(share: Mapping[str, Any], record: ListingRecord) -> dict[str, Any]:
    """What the Site In-charge sees (D27: pickup area only, never the address)."""
    meta = record.meta
    names = {_dish_id(d): d for d in record.dishes}
    return {
        "shareId": share["shareId"],
        "listingId": share["listingId"],
        "siteId": share["siteId"],
        "state": share["state"],
        "platesOffered": share["platesOffered"],
        "platesAccepted": share.get("platesAccepted"),
        "dishes": [
            {
                **d,
                "name": names.get(d["dishId"], {}).get("name"),
                "diet": names.get(d["dishId"], {}).get("diet"),
            }
            for d in share.get("dishes") or ()
        ],
        "verdict": meta.get("verdict"),
        "reasons": meta.get("reasons") or [],
        "safeUntil": meta.get("safeUntil"),
        "expired": bool(meta.get("expired")),
        "photoCount": len(meta.get("photoKeys") or ()),
        "pickupArea": (meta.get("pickupAddress") or {}).get("area"),
        "expectedArrival": share.get("expectedArrival"),
        "matchReason": share.get("matchReason"),
        "reasonCodes": share.get("reasonCodes") or [],
        "caution": bool(share.get("caution")),
        "isTopUp": bool(share.get("isTopUp")),
        "mealServiceId": share.get("mealServiceId"),
        "mealServiceDate": share.get("mealServiceDate"),
        "offeredAt": share.get("offeredAt"),
        "replyBy": share.get("replyBy"),
        "version": share.get("version"),
    }


def list_offers(
    store: MatchingStore,
    listings: ListingStore,
    site_id: str,
    *,
    user_id: str,
    membership: Membership,
    state: str = OFFERED,
) -> dict[str, Any]:
    """`GET /sites/{siteId}/offers?state=` for the Site In-charge or its Org Admin."""
    site = _site(store, site_id)
    authorize(
        user_id,
        membership,
        "LISTING_VIEW",
        Resource(site_ids={site_id}, org_ids={site["orgId"]}),
    )
    out = []
    for share in store.site_shares(site_id, state):
        record = listings.load(share["listingId"])
        if record is not None:
            out.append(offer_view(share, record))
    return {"items": out}


def _snapshot(meta: Mapping[str, Any]) -> VerdictSnapshot:
    return VerdictSnapshot(
        meta["verdict"],
        datetime.fromisoformat(meta["safeUntil"]),
        bool(meta.get("expired")),
        meta["rulesVersion"],
    )


def _not_offered() -> ServiceError:
    return ServiceError(409, "SHARE_NOT_OFFERED", "Already offered elsewhere or decided")


def load_share(store: MatchingStore, share_id: str) -> dict[str, Any]:
    share = store.entity(share_id)
    if share is None or not str(share.get("sk", "")).startswith("SHARE#"):
        raise ServiceError(404, "NOT_FOUND", "Share not found")
    return share


def respond_resource(share: Mapping[str, Any]) -> Resource:
    return Resource(site_ids={share["siteId"]}, org_ids={share["orgId"]})


def _org_status(store: MatchingStore, org_id: str) -> str | None:
    return store.org_statuses([org_id]).get(org_id)


def listing_state_after(
    store: MatchingStore,
    record: ListingRecord,
    changed: Mapping[str, Mapping[str, Any]],
    *,
    discarded: int | None = None,
) -> str:
    """Listing state once the Shares in `changed` (shareId → new fields) are saved."""
    shares = [{**s, **changed.get(s["shareId"], {})} for s in store.shares(record.listing_id)]
    for share_id, fields in changed.items():
        if all(s["shareId"] != share_id for s in shares):
            shares.append(dict(fields))
    disc = int(record.meta.get("discardedPlates") or 0) if discarded is None else discarded
    return listing_state(int(record.meta["plates"]), tallies(shares), [], disc)


def tallies(shares: Sequence[Mapping[str, Any]]) -> list[ShareTally]:
    """Share items → what the domain's Listing state needs."""
    return [ShareTally(s["state"], int(s.get("platesAccepted") or 0)) for s in shares]


@dataclass(frozen=True)
class AcceptResult:
    share: dict[str, Any]
    remainder: int


def accept_share(
    ports: MatchingPorts,
    share_id: str,
    *,
    user_id: str,
    membership: Membership,
    actor: Actor,
    decision: str | None,
    reason: str | None,
    plates: int | None,
    now: datetime,
) -> AcceptResult:
    """`POST /shares/{id}/accept` (criteria 10, 11, 15, 17). First accept wins."""
    for _attempt in range(3):
        share = load_share(ports.store, share_id)
        authorize(
            user_id,
            membership,
            "OFFER_RESPOND",
            respond_resource(share),
            org_status=_org_status(ports.store, share["orgId"]),
        )
        if share["state"] != OFFERED or now >= datetime.fromisoformat(share["replyBy"]):
            raise _not_offered()
        offered = int(share["platesOffered"])
        taken = offered if plates is None else plates
        if isinstance(taken, bool) or not isinstance(taken, int) or not 1 <= taken <= offered:
            raise ServiceError(
                400,
                "VALIDATION_FAILED",
                f"plates must be 1–{offered}",
                {"fields": [{"field": "plates", "code": "OUT_OF_RANGE"}]},
            )
        if decision not in (None, ACCEPT):
            raise ServiceError(400, "VALIDATION_FAILED", "Use /reject to say no")
        record = ports.listings.load(share["listingId"])
        if record is None:
            raise ServiceError(404, "NOT_FOUND", "Listing not found")
        made = record_decision(
            step="OFFER",
            listing_id=record.listing_id,
            entity="SHARE",
            entity_id=share_id,
            actor=actor,
            decision=decision,
            reason=reason,
            snapshot=_snapshot(record.meta),
            now=now,
        )
        at = iso_utc(now)
        fields = {
            "state": share_transition(share["state"], ACCEPTED),
            "platesAccepted": taken,
            "platesUnclaimed": taken,
            "decidedBy": actor.user_id,
            "decidedAt": at,
            "gsi2sk": f"SHARE#{ACCEPTED}#{at}",
            "gsi4pk": f"ORG#{share['orgId']}#OPENSHARES",
            "gsi4sk": at,
        }
        new_state = listing_state_after(ports.store, record, {share_id: {**share, **fields}})
        remainder = offered - taken
        try:
            ports.uow.commit(
                changes=[
                    Update(
                        key=share_key(record.listing_id, share_id),
                        expected_version=int(share["version"]),
                        expect={"state": OFFERED},
                        set=fields,
                    ),
                    Update(
                        key=listing_key(record.listing_id),
                        expected_version=record.version,
                        set={"state": new_state},
                    ),
                ],
                audit=[
                    AuditEntry.create(
                        listing_id=record.listing_id,
                        entity="SHARE",
                        entity_id=share_id,
                        action="SHARE_ACCEPTED",
                        actor=actor,
                        rules_version=share.get("matchRulesVersion"),
                        from_state=OFFERED,
                        to_state=ACCEPTED,
                        snapshot={
                            "platesOffered": offered,
                            "platesAccepted": taken,
                            "matchScore": share.get("matchScore"),
                            "matchFactors": share.get("matchFactors"),
                            "matchRulesVersion": share.get("matchRulesVersion"),
                            "listingState": new_state,
                        },
                        now=now,
                    ),
                    made.audit,
                ],
                events=[
                    made.event,
                    DomainEvent.create(
                        type="ShareAccepted",
                        listing_id=record.listing_id,
                        entity_id=share_id,
                        actor=actor,
                        data={
                            "siteId": share["siteId"],
                            "orgId": share["orgId"],
                            "platesAccepted": taken,
                            "platesUnclaimed": taken,
                            "remainder": remainder,
                            "listingState": new_state,
                        },
                        now=now,
                    ),
                ],
            )
        except ConflictError:
            continue  # the Share or Listing changed meanwhile: re-read
        _cancel_timers(ports.offers, share_id)
        replan(ports, record.listing_id, now=now, parent_share_id=share_id)
        return AcceptResult({**share, **fields, "version": int(share["version"]) + 1}, remainder)
    raise _not_offered()


def _cancel_timers(offers: OfferScheduler, share_id: str) -> None:
    try:
        offers.cancel(share_id)
    except Exception:
        log.exception("Offer timers not cancelled", extra={"shareId": share_id})


# --- Replan: reject, timeout, cancel, partial accept (D74, D75, D87) --------------------


def unplaced(record: ListingRecord, shares: Sequence[Mapping[str, Any]]) -> int:
    """Plates not in an Offered or accepted Share and not discarded."""
    held = sum(int(s["platesOffered"]) for s in shares if s["state"] == OFFERED) + sum(
        int(s.get("platesAccepted") or 0) for s in shares if s["state"] in PLACED_SHARE_STATES
    )
    discarded = int(record.meta.get("discardedPlates") or 0)
    return max(0, int(record.meta["plates"]) - discarded - held)


def dish_fractions(shares: Sequence[Mapping[str, Any]]) -> dict[str, float]:
    """Part of each Dish still unplaced (accepted Shares count their accepted part)."""
    used: dict[str, float] = {}
    for s in shares:
        if s["state"] == OFFERED:
            part = 1.0
        elif s["state"] in PLACED_SHARE_STATES:
            part = int(s.get("platesAccepted") or 0) / int(s["platesOffered"])
        else:
            continue
        for d in s.get("dishes") or ():
            used[d["dishId"]] = used.get(d["dishId"], 0.0) + float(d["ratio"]) * part
    return {k: round(max(0.0, 1.0 - v), 4) for k, v in used.items()}


def replan(
    ports: MatchingPorts,
    listing_id: str,
    *,
    now: datetime,
    parent_share_id: str | None = None,
    radius_km: float | None = None,
    extra_audit: Sequence[AuditEntry] = (),
    extra_events: Sequence[DomainEvent] = (),
) -> str:
    """Plan the Plates still unplaced (criteria 9, 11, 12). Safe to call any time.

    Under the min Share: a Top-up to a Site that accepted, once no Offer is
    pending; none → Donor decides. Otherwise a normal round that skips Sites
    that said no and Sites already holding a Share of this Listing. An empty
    round is announced (`MatchingExhausted`) only when no Offer is pending.
    """
    for _attempt in range(3):
        record = ports.listings.load(listing_id)
        if record is None or record.meta.get("state") not in MATCHABLE_STATES:
            return "SKIPPED_INACTIVE"
        shares = ports.store.shares(listing_id)
        left = unplaced(record, shares)
        if left == 0:
            return "NOTHING_LEFT"
        pending = any(s["state"] == OFFERED for s in shares)
        active = {s["siteId"] for s in shares if s["state"] in (OFFERED, *PLACED_SHARE_STATES)}
        common = {
            "now": now,
            "parent_share_id": parent_share_id,
            "dish_fractions": dish_fractions(shares),
            "radius_km": radius_km,
            "extra_audit": extra_audit,
            "extra_events": extra_events,
        }
        try:
            if left < ports.rules.min_share_plates:
                if pending:
                    return "WAITING_FOR_OFFERS"
                parent_site = next(
                    (s["siteId"] for s in shares if s["shareId"] == parent_share_id), None
                )
                accepting = {s["siteId"] for s in shares if s["state"] == ACCEPTED} - {parent_site}
                result = plan_round(
                    ports, record, left, only_site_ids=accepting, is_top_up=True, **common
                )
            else:
                result = plan_round(
                    ports,
                    record,
                    left,
                    excluded_site_ids=active,
                    announce_empty=not pending,
                    **common,
                )
        except ConflictError:
            continue  # the Listing changed meanwhile: recompute
        if result.exhausted:
            return "EXHAUSTED"
        return "OFFERED" if result.share_ids else "WAITING_FOR_OFFERS"
    log.warning("Replan gave up after conflicts", extra={"listingId": listing_id})
    return "CONFLICT"


def _end_offer(
    ports: MatchingPorts,
    share: Mapping[str, Any],
    record: ListingRecord,
    *,
    to_state: str,
    actor: Actor,
    now: datetime,
    action: str,
    event_type: str,
    reason: str | None = None,
    decision_audit: Sequence[AuditEntry] = (),
    decision_events: Sequence[DomainEvent] = (),
    exclude_site: bool = True,
) -> None:
    """Commit a Share leaving Offered/Accepted (reject, timeout, cancel) with its Audit entry."""
    share_id, at = share["shareId"], iso_utc(now)
    fields: dict[str, Any] = {
        "state": share_transition(share["state"], to_state),
        "decidedBy": actor.user_id,
        "decidedAt": at,
        "reason": reason,
        "gsi2sk": f"SHARE#{to_state}#{at}",
    }
    excluded = list(record.meta.get("excludedSiteIds") or [])
    if exclude_site and share["siteId"] not in excluded:
        excluded.append(share["siteId"])
    new_state = listing_state_after(ports.store, record, {share_id: {**share, **fields}})
    ports.uow.commit(
        changes=[
            Update(
                key=share_key(record.listing_id, share_id),
                expected_version=int(share["version"]),
                expect={"state": share["state"]},
                set=fields,
                remove=["gsi4pk", "gsi4sk"] if share["state"] == ACCEPTED else [],
            ),
            Update(
                key=listing_key(record.listing_id),
                expected_version=record.version,
                set={"excludedSiteIds": excluded, "state": new_state},
            ),
        ],
        audit=[
            AuditEntry.create(
                listing_id=record.listing_id,
                entity="SHARE",
                entity_id=share_id,
                action=action,
                actor=actor,
                rules_version=share.get("matchRulesVersion"),
                from_state=share["state"],
                to_state=to_state,
                reason=reason,
                snapshot={
                    "siteId": share["siteId"],
                    "plates": share.get("platesAccepted") or share["platesOffered"],
                    "matchScore": share.get("matchScore"),
                    "matchFactors": share.get("matchFactors"),
                    "matchRulesVersion": share.get("matchRulesVersion"),
                    "listingState": new_state,
                },
                now=now,
            ),
            *decision_audit,
        ],
        events=[
            *decision_events,
            DomainEvent.create(
                type=event_type,
                listing_id=record.listing_id,
                entity_id=share_id,
                actor=actor,
                data={
                    "siteId": share["siteId"],
                    "orgId": share["orgId"],
                    "plates": share.get("platesAccepted") or share["platesOffered"],
                    "reason": reason,
                    "listingState": new_state,
                },
                now=now,
            ),
        ],
    )


def reject_share(
    ports: MatchingPorts,
    share_id: str,
    *,
    user_id: str,
    membership: Membership,
    actor: Actor,
    reason: str | None,
    now: datetime,
) -> dict[str, Any]:
    """`POST /shares/{id}/reject` with a Reason (criterion 12): the Site is never asked again."""
    for _attempt in range(3):
        share = load_share(ports.store, share_id)
        authorize(user_id, membership, "OFFER_RESPOND", respond_resource(share))
        if share["state"] != OFFERED or now >= datetime.fromisoformat(share["replyBy"]):
            raise _not_offered()
        record = ports.listings.load(share["listingId"])
        if record is None:
            raise ServiceError(404, "NOT_FOUND", "Listing not found")
        made = record_decision(
            step="OFFER",
            listing_id=record.listing_id,
            entity="SHARE",
            entity_id=share_id,
            actor=actor,
            decision="REJECT",
            reason=reason,
            snapshot=_snapshot(record.meta),
            now=now,
        )
        try:
            _end_offer(
                ports,
                share,
                record,
                to_state=REJECTED,
                actor=actor,
                now=now,
                action="SHARE_REJECTED",
                event_type="ShareRejected",
                reason=(reason or "").strip(),
                decision_audit=[made.audit],
                decision_events=[made.event],
            )
        except ConflictError:
            continue
        _cancel_timers(ports.offers, share_id)
        outcome = replan(ports, record.listing_id, now=now, parent_share_id=share_id)
        return {"shareId": share_id, "state": REJECTED, "replan": outcome}
    raise _not_offered()


def cancel_share(
    ports: MatchingPorts,
    share_id: str,
    *,
    user_id: str,
    membership: Membership,
    actor: Actor,
    reason: str | None,
    now: datetime,
) -> dict[str, Any]:
    """`POST /shares/{id}/cancel`: an accepted Share before any Claim (D75) → replanned."""
    text = (reason or "").strip()
    if not text:
        raise ServiceError(400, "REASON_REQUIRED", "A cancel needs a Reason")
    for _attempt in range(3):
        share = load_share(ports.store, share_id)
        authorize(user_id, membership, "OFFER_RESPOND", respond_resource(share))
        if share["state"] != ACCEPTED:
            raise ServiceError(409, "INVALID_TRANSITION", "Only an accepted Share can be cancelled")
        if int(share.get("platesUnclaimed") or 0) < int(share.get("platesAccepted") or 0):
            raise ServiceError(409, "INVALID_TRANSITION", "Volunteers already claimed Plates")
        record = ports.listings.load(share["listingId"])
        if record is None:
            raise ServiceError(404, "NOT_FOUND", "Listing not found")
        try:
            _end_offer(
                ports,
                share,
                record,
                to_state=CANCELLED,
                actor=actor,
                now=now,
                action="SHARE_CANCELLED",
                event_type="ShareCancelled",
                reason=text,
            )
        except ConflictError:
            continue
        outcome = replan(ports, record.listing_id, now=now, parent_share_id=share_id)
        return {"shareId": share_id, "state": CANCELLED, "replan": outcome}
    raise ServiceError(409, "VERSION_CONFLICT", "Changed meanwhile; reload and try again")


def handle_offer_timer(ports: MatchingPorts, payload: Mapping[str, Any], *, now: datetime) -> str:
    """Scheduler target (ADR 0004): reminder at half the Reply Window, timeout at `replyBy`."""
    share_id, kind = payload["shareId"], payload["kind"]
    for _attempt in range(3):
        share = ports.store.entity(share_id)
        if share is None or share.get("state") != OFFERED:
            return "SKIPPED_DECIDED"
        if share.get("replyBy") != payload.get("replyBy"):
            return "SKIPPED_STALE"
        record = ports.listings.load(share["listingId"])
        if record is None:
            return "SKIPPED_DECIDED"
        try:
            if kind == "REMIND":
                if share.get("remindedAt"):
                    return "SKIPPED_DUPLICATE"
                ports.uow.commit(
                    changes=[
                        Update(
                            key=share_key(record.listing_id, share_id),
                            expected_version=int(share["version"]),
                            expect={"state": OFFERED},
                            set={"remindedAt": iso_utc(now)},
                        )
                    ],
                    audit=[
                        AuditEntry.create(
                            listing_id=record.listing_id,
                            entity="SHARE",
                            entity_id=share_id,
                            action="OFFER_REMINDER",
                            actor=SYSTEM_ACTOR,
                            rules_version=share.get("matchRulesVersion"),
                            snapshot={"siteId": share["siteId"], "replyBy": share["replyBy"]},
                            now=now,
                        )
                    ],
                    events=[
                        DomainEvent.create(
                            type="OfferReminder",
                            listing_id=record.listing_id,
                            entity_id=share_id,
                            actor=SYSTEM_ACTOR,
                            data={"siteId": share["siteId"], "replyBy": share["replyBy"]},
                            now=now,
                        )
                    ],
                )
                return "REMINDED"
            if kind != "TIMEOUT":
                raise ValueError(f"Unknown offer timer {kind!r}")
            _end_offer(
                ports,
                share,
                record,
                to_state=TIMED_OUT,
                actor=SYSTEM_ACTOR,
                now=now,
                action="SHARE_TIMED_OUT",
                event_type="ShareTimedOut",
            )
        except ConflictError:
            continue
        replan(ports, record.listing_id, now=now, parent_share_id=share_id)
        return "TIMED_OUT"
    return "SKIPPED_CONFLICT"


def expire_overdue_offers(ports: MatchingPorts, site_id: str, *, now: datetime) -> list[str]:
    """Time out this Site's Offers whose TIMEOUT schedule was lost (ADR 0004 risk).

    Runs when the Site's inbox loads (it polls), so recovery waits at most the grace
    period after `replyBy` plus one poll. Goes through the timer path: same audit,
    events and replan; a schedule firing at the same time loses the conditional write.
    """
    expired = []
    for share in ports.store.site_shares(site_id, OFFERED):
        reply_by = _dt(share.get("replyBy"))
        if reply_by is None or now < reply_by + ports.rules.lost_timer_grace:
            continue
        payload = {"shareId": share["shareId"], "kind": "TIMEOUT", "replyBy": share["replyBy"]}
        if handle_offer_timer(ports, payload, now=now) == "TIMED_OUT":
            expired.append(share["shareId"])
    return expired


# --- No Site left: the Donor chooses (D10, D23, D87) ----------------------------------

KEEP_TRYING, DISCARD = "KEEP_TRYING", "DISCARD"


def _require_owner(user_id: str, membership: Membership, record: ListingRecord) -> None:
    authorize(
        user_id, membership, "LISTING_WITHDRAW", Resource(donor_id=record.meta.get("donorId"))
    )


def cancel_clock(ports: MatchingPorts, listing_id: str) -> None:
    """Closed / Withdrawn: Spoilage Clock alerts are no longer needed (food-safety 04)."""
    if ports.clock is None:
        return
    try:
        ports.clock.cancel(listing_id)
    except Exception:
        log.exception("Clock alerts not cancelled", extra={"listingId": listing_id})


def decide_remainder(
    ports: MatchingPorts,
    listing_id: str,
    *,
    user_id: str,
    membership: Membership,
    actor: Actor,
    action: str,
    reason: str | None,
    now: datetime,
) -> dict[str, Any]:
    """`POST /listings/{id}/remainder` (criterion 13): Keep trying or Discard the rest."""
    record = ports.listings.load(listing_id)
    if record is None:
        raise ServiceError(404, "NOT_FOUND", "Listing not found")
    _require_owner(user_id, membership, record)
    if action not in (KEEP_TRYING, DISCARD):
        raise ServiceError(400, "VALIDATION_FAILED", "action must be KEEP_TRYING or DISCARD")
    matching = record.meta.get("matching") or {}
    shares = ports.store.shares(listing_id)
    left = unplaced(record, shares)
    waiting = matching.get("status") == "EXHAUSTED" or matching.get("remainderAction") == (
        "DONOR_DECIDES"
    )
    if record.meta.get("state") not in MATCHABLE_STATES or not waiting or left == 0:
        raise ServiceError(409, "INVALID_TRANSITION", "No Plates are waiting for your choice")
    text = (reason or "").strip()
    choice = AuditEntry.create(
        listing_id=listing_id,
        entity="LISTING",
        entity_id=listing_id,
        action="KEEP_TRYING" if action == KEEP_TRYING else "PLATES_DISCARDED",
        actor=actor,
        rules_version=ports.rules.version,
        reason=text or None,
        snapshot={"plates": left, "matchRulesVersion": ports.rules.version},
        now=now,
    )
    if action == KEEP_TRYING:
        # Wider radius up to the clock limit; Caution Sites stay in; Sites that said no stay out.
        outcome = replan(ports, listing_id, now=now, radius_km=float("inf"), extra_audit=[choice])
        return {"listingId": listing_id, "action": action, "outcome": outcome}
    if not text:
        raise ServiceError(400, "REASON_REQUIRED", "Discard needs a Reason")
    discarded = int(record.meta.get("discardedPlates") or 0) + left
    new_state = listing_state_after(ports.store, record, {}, discarded=discarded)
    fields: dict[str, Any] = {
        "discardedPlates": discarded,
        "state": new_state,
        "matching": {**matching, "status": "DONE", "unplacedPlates": 0, "remainderAction": None},
    }
    if new_state == LISTING_CLOSED:
        fields["closedAt"] = iso_utc(now)
    ports.uow.commit(
        changes=[Update(key=listing_key(listing_id), expected_version=record.version, set=fields)],
        audit=[choice],
        events=[
            DomainEvent.create(
                type="RemainderDiscarded",
                listing_id=listing_id,
                entity_id=listing_id,
                actor=actor,
                data={"plates": left, "reason": text, "listingState": new_state},
                now=now,
            )
        ],
    )
    if new_state == LISTING_CLOSED:
        cancel_clock(ports, listing_id)
    return {
        "listingId": listing_id,
        "action": action,
        "discardedPlates": discarded,
        "state": new_state,
    }


# --- Donor: progress, withdraw, reduce Plates (D27, D75) -----------------------------

WITHDRAWABLE_STATES = (LISTING_OPEN, LISTING_PARTLY_MATCHED, LISTING_MATCHED)


def shares_view(store: MatchingStore, listing_id: str) -> list[dict[str, Any]]:
    """The Donor's view of each Share: Site area only (D27), state, Plates, Caution."""
    out = []
    areas: dict[str, str | None] = {}
    for s in sorted(store.shares(listing_id), key=lambda x: x.get("offeredAt", "")):
        if s["siteId"] not in areas:
            areas[s["siteId"]] = (store.entity(s["siteId"]) or {}).get("area")
        out.append(
            {
                "shareId": s["shareId"],
                "siteArea": areas[s["siteId"]],
                "state": s["state"],
                "platesOffered": s["platesOffered"],
                "platesAccepted": s.get("platesAccepted"),
                "platesUnclaimed": s.get("platesUnclaimed"),
                "caution": bool(s.get("caution")),
                "isTopUp": bool(s.get("isTopUp")),
                "replyBy": s.get("replyBy"),
                "reason": s.get("reason"),
                "offeredAt": s.get("offeredAt"),
            }
        )
    return out


def _load_owned(
    ports: MatchingPorts, listing_id: str, user_id: str, membership: Membership
) -> ListingRecord:
    record = ports.listings.load(listing_id)
    if record is None:
        raise ServiceError(404, "NOT_FOUND", "Listing not found")
    _require_owner(user_id, membership, record)
    return record


def _claimed(share: Mapping[str, Any]) -> bool:
    return int(share.get("platesUnclaimed") or 0) < int(share.get("platesAccepted") or 0)


def _share_end(
    share, record, to_state, actor, now, reason
) -> tuple[Update, AuditEntry, DomainEvent]:
    at = iso_utc(now)
    update = Update(
        key=share_key(record.listing_id, share["shareId"]),
        expected_version=int(share["version"]),
        expect={"state": share["state"]},
        set={
            "state": share_transition(share["state"], to_state),
            "decidedBy": actor.user_id,
            "decidedAt": at,
            "reason": reason,
            "gsi2sk": f"SHARE#{to_state}#{at}",
        },
        remove=["gsi4pk", "gsi4sk"] if share["state"] == ACCEPTED else [],
    )
    audit = AuditEntry.create(
        listing_id=record.listing_id,
        entity="SHARE",
        entity_id=share["shareId"],
        action=f"SHARE_{to_state}",
        actor=actor,
        rules_version=share.get("matchRulesVersion"),
        from_state=share["state"],
        to_state=to_state,
        reason=reason,
        snapshot={"siteId": share["siteId"], "byDonor": True},
        now=now,
    )
    event = DomainEvent.create(
        type="ShareWithdrawn" if to_state == WITHDRAWN else "ShareCancelled",
        listing_id=record.listing_id,
        entity_id=share["shareId"],
        actor=actor,
        data={
            "siteId": share["siteId"],
            "orgId": share["orgId"],
            "byDonor": True,
            "reason": reason,
        },
        now=now,
    )
    return update, audit, event


def withdraw_listing(
    ports: MatchingPorts,
    listing_id: str,
    *,
    user_id: str,
    membership: Membership,
    actor: Actor,
    reason: str | None,
    now: datetime,
) -> dict[str, Any]:
    """`POST /listings/{id}/withdraw` (criterion 14): Offers pulled, no Job created."""
    record = _load_owned(ports, listing_id, user_id, membership)
    if record.meta.get("state") not in WITHDRAWABLE_STATES:
        raise ServiceError(409, "INVALID_TRANSITION", "This Listing can no longer be withdrawn")
    shares = ports.store.shares(listing_id)
    if any(s["state"] == ACCEPTED and _claimed(s) for s in shares):
        raise ServiceError(409, "INVALID_TRANSITION", "Volunteers already claimed Plates")
    text = (reason or "").strip() or None
    changes, audit, events, offered = [], [], [], []
    for s in shares:
        if s["state"] in (OFFERED, ACCEPTED):
            to_state = WITHDRAWN if s["state"] == OFFERED else CANCELLED
            update, entry, event = _share_end(s, record, to_state, actor, now, text)
            changes.append(update)
            audit.append(entry)
            events.append(event)
            if s["state"] == OFFERED:
                offered.append(s["shareId"])
    listing_set: dict[str, Any] = {
        "state": LISTING_WITHDRAWN,
        "withdrawnAt": iso_utc(now),
        "withdrawReason": text,
    }
    if record.meta.get("gsi1pk"):
        listing_set["gsi1sk"] = f"LST#WITHDRAWN#{record.meta.get('createdAt', '')}"
    changes.insert(
        0, Update(key=listing_key(listing_id), expected_version=record.version, set=listing_set)
    )
    audit.append(
        AuditEntry.create(
            listing_id=listing_id,
            entity="LISTING",
            entity_id=listing_id,
            action="LISTING_WITHDRAWN",
            actor=actor,
            rules_version=record.meta.get("rulesVersion"),
            from_state=record.meta.get("state"),
            to_state=LISTING_WITHDRAWN,
            reason=text,
            now=now,
        )
    )
    events.append(
        DomainEvent.create(
            type="ListingWithdrawn",
            listing_id=listing_id,
            entity_id=listing_id,
            actor=actor,
            data={"reason": text, "shareIds": [s["shareId"] for s in shares]},
            now=now,
        )
    )
    ports.uow.commit(changes=changes, audit=audit, events=events)
    for share_id in offered:
        _cancel_timers(ports.offers, share_id)
    cancel_clock(ports, listing_id)
    return {"listingId": listing_id, "state": LISTING_WITHDRAWN}


def reduce_plates(
    ports: MatchingPorts,
    listing_id: str,
    *,
    user_id: str,
    membership: Membership,
    actor: Actor,
    plates: Any,
    now: datetime,
) -> dict[str, Any]:
    """`PATCH /listings/{id} { plates }`, lower only (D75): unplaced Plates go first, then
    Offered Shares shrink, newest first (withdrawn at 0). Accepted Shares never shrink."""
    record = _load_owned(ports, listing_id, user_id, membership)
    if record.meta.get("state") not in WITHDRAWABLE_STATES:
        raise ServiceError(409, "INVALID_TRANSITION", "Plates can no longer change")
    old = int(record.meta["plates"])
    if isinstance(plates, bool) or not isinstance(plates, int) or not 1 <= plates < old:
        raise ServiceError(
            400,
            "VALIDATION_FAILED",
            f"plates can only go down: 1–{old - 1}",
            {"fields": [{"field": "plates", "code": "LOWER_ONLY"}]},
        )
    shares = ports.store.shares(listing_id)
    excess = old - plates - unplaced(record, shares)
    changes: list[Update | Create] = []
    audit, events, withdrawn = [], [], []
    for s in sorted(
        (s for s in shares if s["state"] == OFFERED), key=lambda x: x["offeredAt"], reverse=True
    ):
        if excess <= 0:
            break
        cut = min(excess, int(s["platesOffered"]))
        excess -= cut
        if cut == int(s["platesOffered"]):
            update, entry, event = _share_end(s, record, WITHDRAWN, actor, now, "PLATES_REDUCED")
            withdrawn.append(s["shareId"])
        else:
            new = int(s["platesOffered"]) - cut
            update = Update(
                key=share_key(listing_id, s["shareId"]),
                expected_version=int(s["version"]),
                expect={"state": OFFERED},
                set={
                    "platesOffered": new,
                    "dishes": [
                        {**d, "ratio": round(float(d["ratio"]) * new / int(s["platesOffered"]), 4)}
                        for d in s.get("dishes") or ()
                    ],
                },
            )
            entry = AuditEntry.create(
                listing_id=listing_id,
                entity="SHARE",
                entity_id=s["shareId"],
                action="SHARE_REDUCED",
                actor=actor,
                rules_version=s.get("matchRulesVersion"),
                snapshot={"siteId": s["siteId"], "from": int(s["platesOffered"]), "to": new},
                now=now,
            )
            event = DomainEvent.create(
                type="ShareReduced",
                listing_id=listing_id,
                entity_id=s["shareId"],
                actor=actor,
                data={"siteId": s["siteId"], "orgId": s["orgId"], "plates": new},
                now=now,
            )
        changes.append(update)
        audit.append(entry)
        events.append(event)
    if excess > 0:
        raise ServiceError(
            409, "INVALID_TRANSITION", "Accepted Plates can't be removed; ask the Site to cancel"
        )
    # Only accepted Shares count as placed, and they never shrink here.
    discarded = int(record.meta.get("discardedPlates") or 0)
    new_state = listing_state(plates, tallies(shares), [], discarded)
    changes.insert(
        0,
        Update(
            key=listing_key(listing_id),
            expected_version=record.version,
            set={"plates": plates, "state": new_state},
        ),
    )
    audit.append(
        AuditEntry.create(
            listing_id=listing_id,
            entity="LISTING",
            entity_id=listing_id,
            action="PLATES_REDUCED",
            actor=actor,
            rules_version=record.meta.get("rulesVersion"),
            snapshot={"from": old, "to": plates},
            now=now,
        )
    )
    events.append(
        DomainEvent.create(
            type="ListingPlatesReduced",
            listing_id=listing_id,
            entity_id=listing_id,
            actor=actor,
            data={"from": old, "to": plates, "listingState": new_state},
            now=now,
        )
    )
    ports.uow.commit(changes=changes, audit=audit, events=events)
    for share_id in withdrawn:
        _cancel_timers(ports.offers, share_id)
    return {"listingId": listing_id, "plates": plates, "state": new_state}
