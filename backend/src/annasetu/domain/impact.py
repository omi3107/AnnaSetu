"""Impact rules (impact-dashboard spec, D46, D48, D53, D73, D92, D93).

Pure. Every impact number comes from domain events: `deltas(event, ctx)` says which
Stats counters change for each scope and period; the aggregator writes them with
atomic ADD (idempotent on `eventId`). Meals Served = Plates in confirmed Deliveries
(D46); Served = only a recorded Site Outcome (D53). Public shapes are area-level
only (D27): hotspots and journeys use configured area centres, never addresses.
"""

import hashlib
import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

from annasetu.config.loader import VersionedConfig
from annasetu.domain.intake import IntakeRules
from annasetu.domain.meal_service import IST

PERIODS = ("TODAY", "WEEK", "WINTER")
TOTAL = "TOTAL"
UNSPECIFIED = "UNSPECIFIED"
_CODE = re.compile(r"[A-Z][A-Z0-9_]{1,39}")
_KG_PER_UNIT = {"KG": 1.0, "LITRE": 1.0, "GRAM": 0.001}
_EARTH_M_PER_DEG = 111_320.0

Delta = dict[tuple[str, str], dict[str, float]]
Stats = dict[tuple[str, str], dict[str, float]]


@dataclass(frozen=True)
class Area:
    id: str
    en: str
    hi: str
    lat: float
    lng: float
    aliases: tuple[str, ...]

    def name(self) -> dict[str, str]:
        return {"en": self.en, "hi": self.hi}


@dataclass(frozen=True)
class ImpactRules:
    version: str
    city: str
    grams_per_plate: int
    unit_kinds: Mapping[str, str]
    week_days: int
    winter_start: tuple[int, int]
    winter_end: tuple[int, int]
    hotspot_jitter_m: int
    hotspot_radius_m: int
    stale_after_s: int
    cache_s: int
    journey_lookback_days: int
    route_trim_m: int
    areas: tuple[Area, ...]
    need_factor: float = 0.7  # Match Rules estimatedNeedFactor (D87)

    @classmethod
    def from_config(
        cls, cfg: VersionedConfig, intake: IntakeRules, need_factor: float = 0.7
    ) -> "ImpactRules":
        d = cfg.data
        p = d["periods"]

        def month_day(s: str) -> tuple[int, int]:
            m, dd = s.split("-")
            return int(m), int(dd)

        return cls(
            version=cfg.version,
            city=str(d["city"]),
            grams_per_plate=intake.grams_per_plate,
            unit_kinds=intake.unit_kinds,
            week_days=int(p["weekDays"]),
            winter_start=month_day(p["winterStart"]),
            winter_end=month_day(p["winterEnd"]),
            hotspot_jitter_m=int(d["hotspotJitterMeters"]),
            hotspot_radius_m=int(d["hotspotRadiusMeters"]),
            stale_after_s=int(d["staleAfterSeconds"]),
            cache_s=int(d["cacheSeconds"]),
            journey_lookback_days=int(d["journeyLookbackDays"]),
            route_trim_m=int(d["journeyRouteTrimMeters"]),
            need_factor=float(need_factor),
            areas=tuple(
                Area(
                    id=a["id"],
                    en=a["en"],
                    hi=a["hi"],
                    lat=float(a["lat"]),
                    lng=float(a["lng"]),
                    aliases=tuple(x.lower() for x in a["aliases"]),
                )
                for a in d["areas"]
            ),
        )

    def area(self, area_id: str | None) -> Area | None:
        return next((a for a in self.areas if a.id == area_id), None)


# --- areas and periods ---


def area_of(text: str | None, rules: ImpactRules) -> Area | None:
    """The configured area whose alias appears in free text (longest alias wins)."""
    t = " ".join((text or "").lower().split())
    if not t:
        return None
    best: tuple[int, Area] | None = None
    for a in rules.areas:
        for alias in a.aliases:
            if alias in t and (best is None or len(alias) > best[0]):
                best = (len(alias), a)
    return best[1] if best else None


def ist_date(moment: datetime) -> date:
    return moment.astimezone(IST).date()


def day_key(d: date | str) -> str:
    return f"DAY#{d if isinstance(d, str) else d.isoformat()}"


def period_days(period: str, today: date, rules: ImpactRules) -> tuple[date, date]:
    """Today = IST date; This week = last N days; This winter = the current (or last)
    winter season, cut at today."""
    if period == "TODAY":
        return today, today
    if period == "WEEK":
        return today - timedelta(days=rules.week_days - 1), today
    if period == "WINTER":
        sm, sd = rules.winter_start
        em, ed = rules.winter_end
        start_year = today.year if (today.month, today.day) >= (sm, sd) else today.year - 1
        start = date(start_year, sm, sd)
        end = date(start_year + (1 if (em, ed) < (sm, sd) else 0), em, ed)
        return start, min(end, today)
    raise ValueError(f"period must be one of {PERIODS}")


# --- estimated kg (D48, D73) ---


def stated_kg(quantity: Mapping[str, Any] | None, rules: ImpactRules) -> float | None:
    if not quantity:
        return None
    kind = rules.unit_kinds.get(str(quantity.get("unit") or "").strip().lower().rstrip("."))
    factor = _KG_PER_UNIT.get(kind or "")
    try:
        value = float(quantity.get("value"))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    if factor is None or not math.isfinite(value) or value <= 0:
        return None
    return value * factor


def estimated_kg(
    plates: int, listing_plates: int | None, quantity: Mapping[str, Any] | None, rules: ImpactRules
) -> float:
    """Share of the Donor's stated kg / litres by Plates, else Plates × grams per Plate."""
    kg = stated_kg(quantity, rules)
    if kg is not None and listing_plates and listing_plates > 0:
        return round(kg * plates / listing_plates, 2)
    return round(plates * rules.grams_per_plate / 1000, 2)


# --- deltas and apply ---


@dataclass(frozen=True)
class ImpactContext:
    """What the aggregator looked up for one event (Listing, Job, Site)."""

    at: datetime
    donor_id: str | None = None
    pickup_area: str | None = None
    site_id: str | None = None
    site_area: str | None = None
    org_id: str | None = None
    volunteer_id: str | None = None
    meal_service_id: str | None = None
    meal_service_date: str | None = None
    listing_plates: int | None = None
    original_quantity: Mapping[str, Any] | None = None
    safe_until: datetime | None = None
    delivered_at: datetime | None = None


def reason_key(reason: str | None) -> str:
    """A Reason as a Stats key: codes as given, free text normalised (≤ 40 chars)."""
    text = (reason or "").strip()
    if not text:
        return UNSPECIFIED
    if _CODE.fullmatch(text):
        return text
    return " ".join(text.lower().split())[:40]


def _scopes(pairs: Sequence[tuple[str, str | None]]) -> list[str]:
    return [f"{kind}#{value}" for kind, value in pairs if value]


def _add(delta: Delta, scopes: Sequence[str], day: str, fields: Mapping[str, float]) -> None:
    for scope in scopes:
        for period in (day, TOTAL):
            row = delta.setdefault((scope, period), {})
            for k, v in fields.items():
                row[k] = row.get(k, 0) + v


def deltas(event: Mapping[str, Any], ctx: ImpactContext, rules: ImpactRules) -> Delta:
    """Counter changes per (scope, period) for one domain event. Unknown types → {}."""
    t = event.get("type")
    data = event.get("data") or {}
    city = ("CITY", rules.city)
    day = day_key(ist_date(ctx.at))
    delivery = _scopes(
        [
            city,
            ("AREA", ctx.site_area),
            ("SITE", ctx.site_id),
            ("DONOR", ctx.donor_id),
            ("ORG", ctx.org_id),
            ("VOL", ctx.volunteer_id),
        ]
    )
    meal = (
        _scopes([("MEAL", f"{ctx.site_id}#{ctx.meal_service_id}")])
        if ctx.site_id and ctx.meal_service_id
        else []
    )
    out: Delta = {}
    if t == "ListingConfirmed":
        plates = int(data.get("plates") or 0)
        verdict = str(data.get("verdict") or "unknown").lower()
        fields = {"platesListed": plates, f"verdictCounts.{verdict}": 1}
        _add(out, _scopes([city, ("AREA", ctx.pickup_area), ("DONOR", ctx.donor_id)]), day, fields)
    elif t == "JobDelivered":
        plates = int(data.get("plates") or 0)
        fields = {
            "mealsServed": plates,
            "platesDelivered": plates,
            "platesOutcomeNotRecorded": plates,
            "estimatedKg": estimated_kg(plates, ctx.listing_plates, ctx.original_quantity, rules),
        }
        if ctx.safe_until is not None and ctx.at < ctx.safe_until:
            fields["deliveredWithinSafeTime"] = plates
        _add(out, delivery, day, fields)
        _add(out, meal, day_key(ctx.meal_service_date or ist_date(ctx.at)), fields)
    elif t == "SiteOutcomeRecorded":
        served = int(data.get("platesServed") or 0)
        lost = int(data.get("platesDiscarded") or 0)
        fields = {
            "platesServed": served,
            "platesDiscarded": lost,
            "platesOutcomeNotRecorded": -(served + lost),
        }
        if lost:
            fields[f"discardsByReason.{reason_key(data.get('reason'))}"] = 1
        delivered_day = day_key(ist_date(ctx.delivered_at or ctx.at))
        _add(out, delivery, delivered_day, fields)
    elif t in ("JobDiscarded", "RemainderDiscarded"):
        fields = {
            "platesDiscarded": int(data.get("plates") or 0),
            f"discardsByReason.{reason_key(data.get('reason'))}": 1,
        }
        if t == "JobDiscarded":
            scopes = delivery
        else:
            scopes = _scopes([city, ("AREA", ctx.pickup_area), ("DONOR", ctx.donor_id)])
        _add(out, scopes, day, fields)
    elif t == "DecisionMade":
        scopes = _scopes([city, ("DONOR", ctx.donor_id), ("ORG", ctx.org_id)])
        if data.get("decision") == "REJECT":
            key = f"rejectionsByReason.{data.get('step')}:{reason_key(data.get('reason'))}"
            _add(out, scopes, day, {key: 1})
        elif data.get("verdict") == "UNSAFE" or data.get("expired"):
            _add(out, scopes, day, {"unsafeAccepted": 1})
    return out


def apply(stats: Stats, delta: Delta) -> Stats:
    """Stats after a delta (pure; the adapter does the same with atomic ADD)."""
    out = {k: dict(v) for k, v in stats.items()}
    for key, fields in delta.items():
        row = out.setdefault(key, {})
        for f, v in fields.items():
            row[f] = row.get(f, 0) + v
    return out


def fold(row: Mapping[str, Any]) -> dict[str, Any]:
    """Flat `map.key` counters → nested maps (`verdictCounts`, `…ByReason`)."""
    out: dict[str, Any] = {}
    for k, v in row.items():
        head, dot, tail = k.partition(".")
        if dot:
            out.setdefault(head, {})[tail] = v
        else:
            out[k] = v
    return out


def sum_rows(rows: Sequence[Mapping[str, Any]]) -> dict[str, float]:
    total: dict[str, float] = {}
    for row in rows:
        for k, v in row.items():
            if isinstance(v, int | float) and not isinstance(v, bool):
                total[k] = total.get(k, 0) + v
    return total


def _num(v: float) -> int | float:
    return int(v) if float(v).is_integer() else round(float(v), 2)


def tiles(stats: Mapping[str, Any]) -> dict[str, Any]:
    delivered = stats.get("platesDelivered") or 0
    within = stats.get("deliveredWithinSafeTime") or 0
    return {
        "mealsServed": _num(stats.get("mealsServed") or 0),
        "estimatedKg": _num(stats.get("estimatedKg") or 0),
        "pctWithinSafeTime": round(100 * within / delivered) if delivered else None,
    }


# --- hunger gap (D92) ---


def hunger_gap(rows: Sequence[Mapping[str, Any]], rules: ImpactRules) -> list[dict[str, Any]]:
    """% of Headcount fed per area per Meal Service. Rows: {area, mealService, headcount,
    platesReceived}. Unknown areas and zero Headcount are left out; fed ≤ Headcount."""
    groups: dict[tuple[str, str], list[int]] = {}
    for r in rows:
        area = rules.area(r.get("area"))
        head = int(r.get("headcount") or 0)
        if area is None or head <= 0:
            continue
        g = groups.setdefault((area.id, str(r.get("mealService") or "")), [0, 0])
        g[0] += head
        g[1] += min(int(r.get("platesReceived") or 0), head)
    out = []
    for (area_id, meal), (head, fed) in sorted(groups.items()):
        area = rules.area(area_id)
        assert area is not None
        out.append(
            {
                "areaId": area_id,
                "areaName": area.name(),
                "mealService": meal,
                "headcount": head,
                "fed": fed,
                "pctFed": round(100 * fed / head),
            }
        )
    return out


# --- hotspots (D93, D27) ---


def _jitter(area: Area, rules: ImpactRules) -> tuple[float, float]:
    """A stable offset ≤ jitter radius from the area centre (hash of the area id)."""
    h = hashlib.sha256(area.id.encode()).digest()
    angle = h[0] / 255 * 2 * math.pi
    dist = h[1] / 255 * rules.hotspot_jitter_m
    dlat = dist * math.cos(angle) / _EARTH_M_PER_DEG
    dlng = dist * math.sin(angle) / (_EARTH_M_PER_DEG * math.cos(math.radians(area.lat)))
    return round(area.lat + dlat, 4), round(area.lng + dlng, 4)


def hotspots(meals_by_area: Mapping[str, float], rules: ImpactRules) -> list[dict[str, Any]]:
    out = []
    for area_id, meals in sorted(meals_by_area.items()):
        area = rules.area(area_id)
        if area is None or not meals or meals <= 0:
            continue
        lat, lng = _jitter(area, rules)
        out.append(
            {
                "areaId": area.id,
                "areaName": area.name(),
                "lat": lat,
                "lng": lng,
                "radiusMeters": rules.hotspot_radius_m,
                "mealsServed": _num(meals),
            }
        )
    return out


# --- journey of a meal (D93) ---

_SERVED = ("SERVED", "PARTLY_SERVED")


def _parse(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def _metres(a: Sequence[float], b: Sequence[float]) -> float:
    """Great-circle distance between two [lng, lat] points."""
    lng1, lat1, lng2, lat2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    )
    return 2 * 6_371_000 * math.asin(math.sqrt(h))


def _cut_start(line: list[list[float]], trim_m: float) -> list[list[float]] | None:
    walked = 0.0
    for i in range(1, len(line)):
        seg = _metres(line[i - 1], line[i])
        if walked + seg > trim_m:
            f = (trim_m - walked) / seg
            a, b = line[i - 1], line[i]
            start = [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f]
            return [start, *line[i:]]
        walked += seg
    return None


def trim_route(line: Sequence[Sequence[float]], trim_m: float) -> list[list[float]] | None:
    """The road route with `trim_m` cut off each end, so neither the pickup spot nor the
    Site's address shows (D27, D93). None when the route is too short to trim."""
    pts = [[float(p[0]), float(p[1])] for p in line]
    if len(pts) < 2:
        return None
    head = _cut_start(pts, trim_m)
    if head is None:
        return None
    tail = _cut_start(head[::-1], trim_m)
    return tail[::-1] if tail and len(tail) >= 2 else None


def journey(
    listing: Mapping[str, Any],
    job: Mapping[str, Any],
    site: Mapping[str, Any],
    rules: ImpactRules,
    route: Sequence[Sequence[float]] | None = None,
) -> dict[str, Any] | None:
    """Public-safe timeline of one confirmed Delivery: times, the Donor's food photo,
    Donor Type and areas. Never Hand-over / Split Proof photos, names or addresses."""
    if job.get("state") != "DELIVERED":
        return None
    pickup = area_of((listing.get("pickupAddress") or {}).get("area"), rules)
    drop = area_of(site.get("area"), rules)
    if pickup is None or drop is None:
        return None
    steps_src = [
        ("COOKED", listing.get("cookedAt")),
        ("LISTED", listing.get("confirmedAt")),
        ("ACCEPTED", job.get("assignedAt")),
        ("PICKED_UP", job.get("pickedUpAt")),
        ("DELIVERED", job.get("deliveredAt")),
    ]
    if job.get("siteOutcome") in _SERVED:
        steps_src.append(("SERVED", job.get("outcomeAt")))
    steps = [{"step": s, "at": str(at)} for s, at in steps_src if _parse(at)]
    cooked, delivered = _parse(listing.get("cookedAt")), _parse(job.get("deliveredAt"))
    photos = listing.get("photoKeys") or []
    return {
        "listingId": listing.get("listingId"),
        "donorType": listing.get("donorType"),
        "plates": int(job.get("platesDelivered") or job.get("plates") or 0),
        "photoKey": photos[0] if photos else None,
        "pickupArea": {"id": pickup.id, "name": pickup.name()},
        "siteArea": {"id": drop.id, "name": drop.name()},
        "steps": steps,
        "timeToPlateMinutes": (
            int((delivered - cooked).total_seconds() // 60) if cooked and delivered else None
        ),
        # Trimmed road route when one was stored; else a line between area centres.
        "route": [list(p) for p in route]
        if route
        else [[pickup.lng, pickup.lat], [drop.lng, drop.lat]],
        "routeKind": "ROAD" if route else "AREA",
    }
