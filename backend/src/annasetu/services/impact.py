"""Impact use cases (impact-dashboard spec, D46, D50–D53, D73, D93; ADR 0003).

`aggregate`: one domain event → Stats counters (looks up Listing, Job, Site for the
scopes). Public reads are area-level only (D27, D50) and never carry safety fields
(D51).
"""

import json
import logging
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

from annasetu.adapters.accounts import AccountStore
from annasetu.adapters.job_store import JobStore
from annasetu.adapters.listing_store import ListingStore, listing_key
from annasetu.adapters.stats_store import StatsStore
from annasetu.adapters.unit_of_work import ConflictError, Update
from annasetu.domain import impact
from annasetu.domain.audit import Actor, AuditEntry
from annasetu.domain.impact import ImpactContext, ImpactRules
from annasetu.domain.permissions import Membership, Resource
from annasetu.domain.timefmt import iso_utc
from annasetu.services.accounts import authorize
from annasetu.services.errors import ServiceError

log = logging.getLogger(__name__)

AGGREGATED_EVENTS = (
    "ListingConfirmed",
    "JobDelivered",
    "SiteOutcomeRecorded",
    "JobDiscarded",
    "RemainderDiscarded",
    "DecisionMade",
)
_JOB_EVENTS = ("JobDelivered", "SiteOutcomeRecorded", "JobDiscarded")


@dataclass
class ImpactPorts:
    stats: StatsStore
    listings: ListingStore
    jobs: JobStore
    accounts: AccountStore
    rules: ImpactRules
    media: Any = None  # MediaStore: presigned GET for the journey's food photo
    uow: Any = None  # UnitOfWork: hide a journey
    travel: Any = None  # TravelTimes: road route for the journey replay


def _dt(value: Any) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def _area_id(text: Any, rules: ImpactRules) -> str | None:
    area = impact.area_of(text, rules)
    return area.id if area else None


def context_for(ports: ImpactPorts, event: Mapping[str, Any]) -> ImpactContext:
    """Look up what the counters need: Donor + pickup area, Site area, Org, Volunteer."""
    data = event.get("data") or {}
    rules = ports.rules
    listing_id = event.get("listingId")
    record = ports.listings.load(str(listing_id)) if listing_id else None
    meta = record.meta if record else {}
    job: Mapping[str, Any] = {}
    if event.get("type") in _JOB_EVENTS or (
        event.get("type") == "DecisionMade" and data.get("entity") == "JOB"
    ):
        job = ports.jobs.job(str(event.get("entityId"))) or {}
    site_id = data.get("siteId") or job.get("siteId")
    site = ports.jobs.site(str(site_id)) if site_id else None
    return ImpactContext(
        at=_dt(event.get("at")) or datetime.now().astimezone(),
        donor_id=meta.get("donorId"),
        pickup_area=_area_id((meta.get("pickupAddress") or {}).get("area"), rules),
        site_id=site_id,
        site_area=_area_id((site or {}).get("area"), rules),
        org_id=data.get("orgId") or job.get("orgId"),
        volunteer_id=job.get("volunteerId"),
        meal_service_id=data.get("mealServiceId") or job.get("mealServiceId"),
        meal_service_date=data.get("mealServiceDate") or job.get("mealServiceDate"),
        listing_plates=int(meta["plates"]) if meta.get("plates") else None,
        original_quantity=meta.get("originalQuantity"),
        safe_until=_dt(meta.get("safeUntil")),
        delivered_at=_dt(job.get("deliveredAt")),
    )


def _point(loc: Mapping[str, Any] | None) -> tuple[float, float] | None:
    if loc and loc.get("lat") is not None and loc.get("lng") is not None:
        return float(loc["lat"]), float(loc["lng"])
    return None


def _journey_route(ports: ImpactPorts, event: Mapping[str, Any]) -> dict[str, str]:
    """Road route pickup → Site, ends trimmed (D27); stored as JSON, never the raw ends.
    One route call per Delivery; none when either point or the service is missing."""
    if ports.travel is None:
        return {}
    record = ports.listings.load(str(event["listingId"]))
    job = ports.jobs.job(str(event.get("entityId"))) or {}
    site = ports.jobs.site(str(job.get("siteId"))) if job.get("siteId") else None
    origin = _point((record.meta if record else {}).get("pickupAddress"))
    dest = _point((site or {}).get("location"))
    if origin is None or dest is None:
        return {}
    line = ports.travel.route(origin, dest)
    trimmed = impact.trim_route(line, ports.rules.route_trim_m) if line else None
    return (
        {"route": json.dumps([[round(x, 5), round(y, 5)] for x, y in trimmed])} if trimmed else {}
    )


def aggregate(ports: ImpactPorts, event: Mapping[str, Any]) -> str:
    """APPLIED, DUPLICATE (event already counted) or IGNORED (nothing to count)."""
    if event.get("type") not in AGGREGATED_EVENTS:
        return "IGNORED"
    delta = impact.deltas(event, context_for(ports, event), ports.rules)
    if not delta:
        return "IGNORED"
    puts = []
    if event.get("type") == "JobDelivered" and event.get("listingId"):
        # Journey index: newest confirmed Deliveries for the public replay (D93).
        puts.append(
            {
                "pk": f"JOURNEYS#{ports.rules.city}",
                "sk": f"{event.get('at')}#{event.get('entityId')}",
                "listingId": event["listingId"],
                "jobId": event.get("entityId"),
                "deliveredAt": event.get("at"),
                **_journey_route(ports, event),
            }
        )
    applied = ports.stats.apply(str(event["eventId"]), delta, puts)
    return "APPLIED" if applied else "DUPLICATE"


# --- reads ---

FUNNEL_FIELDS = (
    "platesListed",
    "platesDelivered",
    "platesServed",
    "platesDiscarded",
    "platesOutcomeNotRecorded",
    "deliveredWithinSafeTime",
)


def parse_period(raw: str | None) -> str:
    period = (raw or "TODAY").upper()
    if period not in impact.PERIODS:
        raise ServiceError(
            400,
            "VALIDATION_FAILED",
            "Unknown period",
            {"fields": [{"field": "period", "code": "UNKNOWN_VALUE"}]},
        )
    return period


def check_city(ports: ImpactPorts, city: str | None) -> str:
    c = (city or ports.rules.city).lower()
    if c != ports.rules.city:
        raise ServiceError(404, "NOT_FOUND", "No impact data for this city")
    return c


def period_stats(
    ports: ImpactPorts, scope: str, period: str, today: date
) -> tuple[dict[str, float], date, date]:
    start, end = impact.period_days(period, today, ports.rules)
    rows = ports.stats.rows(scope, start.isoformat(), end.isoformat())
    return impact.sum_rows(rows), start, end


def public_impact(
    ports: ImpactPorts, *, city: str | None, period: str | None, now: datetime
) -> dict[str, Any]:
    """`GET /public/impact`: headline tiles for the city (D50, D51, D73)."""
    c = check_city(ports, city)
    p = parse_period(period)
    stats, start, end = period_stats(ports, f"CITY#{c}", p, impact.ist_date(now))
    return {
        "city": c,
        "period": p,
        "from": start.isoformat(),
        "to": end.isoformat(),
        "tiles": impact.tiles(stats),
        "updatedAt": iso_utc(now),
    }


def _hunger_rows(ports: ImpactPorts, start: date, end: date) -> list[dict[str, Any]]:
    """Headcount records (entered, or created by a counted Delivery) in the period. With no
    Headcount entered, capacity × need factor stands in (D87); a record-less day is not shown."""
    rows: list[dict[str, Any]] = []
    for site in ports.jobs.sites(ports.rules.city):
        names = {m.get("mealServiceId"): m.get("name") for m in site.get("mealServices") or []}
        area = _area_id(site.get("area"), ports.rules)
        for hc in ports.jobs.headcounts(str(site["siteId"]), start.isoformat()):
            _, day, ms = str(hc["sk"]).split("#", 2)
            if day > end.isoformat():
                continue
            head = _headcount(hc, site, ports.rules)
            rows.append(
                {
                    "area": area,
                    "mealService": names.get(ms) or ms,
                    "headcount": int(head),
                    "platesReceived": int(hc.get("platesReceived") or 0),
                }
            )
    return rows


def _headcount(hc: Mapping[str, Any], site: Mapping[str, Any], rules: Any) -> int:
    """Entered Headcount (0 is real), else capacity × need factor (D87)."""
    head = hc.get("headcount")
    if head is None:
        return round(float(site.get("capacity") or 0) * rules.need_factor)
    return int(head)


def public_view(
    ports: ImpactPorts, view: str, *, city: str | None, period: str | None, now: datetime
) -> dict[str, Any]:
    """`GET /public/impact/views/{view}` (impact-dashboard 03–05). Area-level only."""
    c = check_city(ports, city)
    p = parse_period(period)
    today = impact.ist_date(now)
    updated = iso_utc(now)
    if view == "hunger-gap":
        start, end = impact.period_days(p, today, ports.rules)
        rows = impact.hunger_gap(_hunger_rows(ports, start, end), ports.rules)
        return {"period": p, "rows": rows, "updatedAt": updated}
    if view == "funnel":
        stats, _, _ = period_stats(ports, f"CITY#{c}", p, today)
        g = lambda k: int(stats.get(k) or 0)  # noqa: E731
        funnel = {
            "listed": g("platesListed"),
            "delivered": g("platesDelivered"),
            "served": g("platesServed"),
            "notRecorded": g("platesOutcomeNotRecorded"),
            "discarded": g("platesDiscarded"),
        }
        return {"period": p, "funnel": funnel, "updatedAt": updated}
    if view == "festive-calendar":
        start, end = impact.period_days("WINTER", today, ports.rules)
        by_day = {
            str(r["sk"])[4:]: r.get("mealsServed") or 0
            for r in ports.stats.rows(f"CITY#{c}", start.isoformat(), end.isoformat())
        }
        days = []
        d = start
        while d <= end:
            days.append({"date": d.isoformat(), "mealsServed": int(by_day.get(d.isoformat(), 0))})
            d += timedelta(days=1)
        return {
            "from": start.isoformat(),
            "to": end.isoformat(),
            "days": days,
            "updatedAt": updated,
        }
    if view == "meal-journey":
        return {"journey": latest_journey(ports, now), "updatedAt": updated}
    if view == "live-map":
        meals = {
            area.id: period_stats(ports, f"AREA#{area.id}", p, today)[0].get("mealsServed", 0)
            for area in ports.rules.areas
        }
        return {"period": p, "hotspots": impact.hotspots(meals, ports.rules), "updatedAt": updated}
    raise ServiceError(404, "NOT_FOUND", f"No such view: {view}")


# --- journey of a meal (D93) ---


def latest_journey(ports: ImpactPorts, now: datetime) -> dict[str, Any] | None:
    """The newest confirmed Delivery within the lookback that is not hidden and whose
    areas are known. Only the Donor's food photo is public (criterion 5)."""
    since = now - timedelta(days=ports.rules.journey_lookback_days)
    for entry in ports.stats.recent_journeys(ports.rules.city):
        delivered = _dt(entry.get("deliveredAt"))
        if delivered is None or delivered < since:
            break
        record = ports.listings.load(str(entry["listingId"]))
        if record is None or record.meta.get("journeyHidden"):
            continue
        job = ports.jobs.job(str(entry["jobId"])) or {}
        site = ports.jobs.site(str(job.get("siteId"))) if job.get("siteId") else None
        donor = ports.accounts.donor(str(record.meta.get("donorId"))) or {}
        listing = {**record.meta, "donorType": donor.get("donorType")}
        route = json.loads(entry["route"]) if entry.get("route") else None
        out = impact.journey(listing, job, site or {}, ports.rules, route)
        if out is None:
            continue
        key = out.get("photoKey")
        out["photoUrl"] = ports.media.presign_get(key) if key and ports.media else None
        return out
    return None


def hide_journey(
    ports: ImpactPorts,
    listing_id: str,
    *,
    user_id: str,
    membership: Membership,
    actor: Actor,
    now: datetime,
) -> dict[str, Any]:
    """`POST /admin/journeys/{listingId}/hide`: Platform Admin only; audited (D93)."""
    authorize(user_id, membership, "JOURNEY_HIDE", Resource())
    record = ports.listings.load(listing_id)
    if record is None:
        raise ServiceError(404, "NOT_FOUND", "No such Listing")
    if not record.meta.get("journeyHidden"):
        try:
            ports.uow.commit(
                changes=[
                    Update(
                        key=listing_key(listing_id),
                        expected_version=record.version,
                        set={"journeyHidden": True},
                    )
                ],
                audit=[
                    AuditEntry.create(
                        listing_id=listing_id,
                        entity="LISTING",
                        entity_id=listing_id,
                        action="JOURNEY_HIDDEN",
                        actor=actor,
                        rules_version=ports.rules.version,
                        snapshot={"journeyHidden": True},
                        now=now,
                    )
                ],
            )
        except ConflictError as e:
            raise ServiceError(409, "VERSION_CONFLICT", "Changed meanwhile; try again") from e
    return {"listingId": listing_id, "journeyHidden": True}


# --- role impact views (impact-dashboard 06; D27, criterion 9) ---

OUTCOME_LIMIT = 10


def _counts(stats: Mapping[str, Any]) -> dict[str, Any]:
    """Tiles + funnel counts; never safety fields (D51)."""
    out = impact.tiles(stats)
    for k in FUNNEL_FIELDS:
        out[k] = int(stats.get(k) or 0)
    return out


def _listing_outcomes(ports: ImpactPorts, donor_id: str) -> list[dict[str, Any]]:
    listings = [x for x in ports.jobs.donor_listings(donor_id) if x.get("state") != "DRAFT"]
    listings.sort(key=lambda x: str(x.get("confirmedAt") or x.get("createdAt") or ""), reverse=True)
    out = []
    for meta in listings[:OUTCOME_LIMIT]:
        jobs = ports.jobs.jobs(str(meta["listingId"]))
        delivered = [j for j in jobs if j.get("state") == "DELIVERED"]
        reasons = sorted(
            {
                str(r)
                for j in jobs
                for r in (
                    j.get("outcomeReason"),
                    j.get("reason") if j.get("state") == "DISCARDED" else None,
                )
                if r
            }
        )
        out.append(
            {
                "listingId": meta["listingId"],
                "confirmedAt": meta.get("confirmedAt"),
                "state": meta.get("state"),
                "plates": int(meta.get("plates") or 0),
                "delivered": sum(int(j.get("platesDelivered") or 0) for j in delivered),
                "served": sum(int(j.get("platesServed") or 0) for j in delivered),
                "notRecorded": sum(
                    int(j.get("platesDelivered") or 0)
                    for j in delivered
                    if not j.get("siteOutcome")
                ),
                "discarded": sum(int(j.get("platesOutcomeDiscarded") or 0) for j in delivered)
                + sum(int(j.get("plates") or 0) for j in jobs if j.get("state") == "DISCARDED")
                + int(meta.get("discardedPlates") or 0),
                "reasons": reasons,
            }
        )
    return out


def _org_view(ports: ImpactPorts, org_id: str, start: date, end: date) -> dict[str, Any]:
    rows, trend = [], {}
    for site in ports.jobs.org_sites(org_id):
        sid = str(site["siteId"])
        meals = []
        for ms in site.get("mealServices") or []:
            mid = ms.get("mealServiceId")
            got = impact.sum_rows(
                ports.stats.rows(f"MEAL#{sid}#{mid}", start.isoformat(), end.isoformat())
            )
            meals.append(
                {
                    "mealServiceId": mid,
                    "name": ms.get("name"),
                    "mealsServed": int(got.get("mealsServed") or 0),
                }
            )
        head = received = 0
        for hc in ports.jobs.headcounts(sid, start.isoformat()):
            day = str(hc["sk"]).split("#")[1]
            if day > end.isoformat():
                continue
            h = _headcount(hc, site, ports.rules)
            r = int(hc.get("platesReceived") or 0)
            head, received = head + h, received + r
            t = trend.setdefault(day, {"date": day, "headcount": 0, "platesReceived": 0})
            t["headcount"] += h
            t["platesReceived"] += r
        site_stats = impact.sum_rows(
            ports.stats.rows(f"SITE#{sid}", start.isoformat(), end.isoformat())
        )
        rows.append(
            {
                "siteId": sid,
                "name": site.get("name"),
                "area": site.get("area"),
                "mealsServed": int(site_stats.get("mealsServed") or 0),
                "mealServices": meals,
                "headcount": head,
                "platesReceived": received,
            }
        )
    return {"sites": rows, "trend": [trend[d] for d in sorted(trend)]}


def impact_me(
    ports: ImpactPorts,
    *,
    user_id: str,
    membership: Membership,
    period: str | None,
    now: datetime,
) -> dict[str, Any]:
    """`GET /impact/me`: only the active role's own scope (criterion 9, D27)."""
    p = parse_period(period)
    active = membership.as_active_role(user_id)
    role, scope = active.role, active.scope_id
    resource = {
        "DONOR": Resource(donor_id=scope),
        "SITE_INCHARGE": Resource(site_ids=frozenset({scope or ""})),
        "VOLUNTEER": Resource(volunteer_ids=frozenset({user_id}), org_ids=frozenset({scope or ""})),
        "ORG_ADMIN": Resource(org_ids=frozenset({scope or ""})),
    }.get(role, Resource())
    authorize(user_id, membership, "IMPACT_VIEW", resource)
    stats_scope = {
        "DONOR": f"DONOR#{scope}",
        "SITE_INCHARGE": f"SITE#{scope}",
        "VOLUNTEER": f"VOL#{user_id}",
        "ORG_ADMIN": f"ORG#{scope}",
        "PLATFORM_ADMIN": f"CITY#{ports.rules.city}",
    }[role]
    today = impact.ist_date(now)
    stats, start, end = period_stats(ports, stats_scope, p, today)
    out: dict[str, Any] = {
        "role": role,
        "period": p,
        "from": start.isoformat(),
        "to": end.isoformat(),
        "totals": _counts(stats),
        "updatedAt": iso_utc(now),
    }
    if role == "DONOR":
        out["listings"] = _listing_outcomes(ports, str(scope))
    elif role == "ORG_ADMIN":
        out.update(_org_view(ports, str(scope), start, end))
    elif role == "PLATFORM_ADMIN":
        out["fairness"] = impact.hunger_gap(_hunger_rows(ports, start, end), ports.rules)
    return out


# --- Platform Admin safety metrics (impact-dashboard 07; D51, criterion 10) ---


def safety_metrics(
    ports: ImpactPorts,
    *,
    user_id: str,
    membership: Membership,
    period: str | None,
    now: datetime,
) -> dict[str, Any]:
    """`GET /admin/safety-metrics`: Platform Admin only; no other route returns these."""
    authorize(user_id, membership, "SAFETY_METRICS_VIEW", Resource())
    p = parse_period(period)
    stats, start, end = period_stats(ports, f"CITY#{ports.rules.city}", p, impact.ist_date(now))
    nested = impact.fold(stats)

    def by_count(m: Mapping[str, Any]) -> list[tuple[str, int]]:
        return sorted(((k, int(v)) for k, v in m.items() if v), key=lambda kv: (-kv[1], kv[0]))

    rejections = []
    for key, n in by_count(nested.get("rejectionsByReason") or {}):
        step, _, reason = key.partition(":")
        rejections.append({"step": step, "reason": reason, "count": n})
    verdicts = nested.get("verdictCounts") or {}
    return {
        "period": p,
        "from": start.isoformat(),
        "to": end.isoformat(),
        "verdictCounts": {v: int(verdicts.get(v) or 0) for v in ("safe", "caution", "unsafe")},
        "unsafeAccepted": int(stats.get("unsafeAccepted") or 0),
        "rejections": rejections,
        "discards": [
            {"reason": k, "count": n} for k, n in by_count(nested.get("discardsByReason") or {})
        ],
        "outcomeNotRecorded": int(stats.get("platesOutcomeNotRecorded") or 0),
        "updatedAt": iso_utc(now),
    }
