"""Matching: candidate Sites and Match Score (matching-offers spec, D21, D87, D92).

Pure and deterministic: same inputs and Match Rules → same candidates and
scores (criterion 16). No AI in ranking.
"""

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from types import MappingProxyType
from typing import Any

from annasetu.config.loader import VersionedConfig
from annasetu.domain.meal_service import (
    MealService,
    MealServiceSlot,
    Need,
    is_paused,
    meal_service_at,
    need,
    target_meal_service,
)
from annasetu.domain.safety import Reason

CAUTION_LATE = "CAUTION_LATE_FOR_SERVING"
CAUTION_OUTSIDE_MEAL_TIMES = "CAUTION_OUTSIDE_MEAL_TIMES"
FACTORS = ("need", "margin", "travel", "volunteers", "fairness", "reliability")
_LOWER_IS_BETTER = frozenset({"travel", "fairness"})


class MatchRulesError(ValueError):
    pass


@dataclass(frozen=True)
class MatchRules:
    version: str
    weights: Mapping[str, float]
    start_radius_km: float
    serve_buffer: timedelta
    pickup_estimate: timedelta
    estimated_need_factor: float
    fairness_days: int
    min_share_plates: int
    never_split_under: int
    max_shares: int
    reply_max: timedelta
    reply_fraction: float
    reply_floor: timedelta

    @classmethod
    def from_config(cls, cfg: VersionedConfig) -> "MatchRules":
        d = cfg.data
        try:
            reply = d["replyWindow"]
            return cls(
                version=cfg.version,
                weights=MappingProxyType({f: float(d["weights"][f]) for f in FACTORS}),
                start_radius_km=float(d["startRadiusKm"]),
                serve_buffer=timedelta(minutes=int(d["serveBufferMinutes"])),
                pickup_estimate=timedelta(minutes=int(d["pickupEstimateMinutes"])),
                estimated_need_factor=float(d["estimatedNeedFactor"]),
                fairness_days=int(d["fairnessDays"]),
                min_share_plates=int(d["minSharePlates"]),
                never_split_under=int(d["neverSplitUnderPlates"]),
                max_shares=int(d["maxSharesPerRound"]),
                reply_max=timedelta(minutes=int(reply["maxMinutes"])),
                reply_fraction=float(reply["fractionOfTimeLeft"]),
                reply_floor=timedelta(minutes=int(reply["floorMinutes"])),
            )
        except (KeyError, TypeError, ValueError) as e:
            raise MatchRulesError(f"Match Rules {cfg.version}: missing or bad field ({e})") from e


@dataclass(frozen=True)
class MatchDish:
    dish_id: str
    diet: str
    indivisible: bool = False
    plates: int | None = None


@dataclass(frozen=True)
class FoodToMatch:
    """What matching needs from a confirmed Listing."""

    listing_id: str
    plates: int
    safe_until: datetime
    needs_reheat: bool
    dishes: tuple[MatchDish, ...]


@dataclass(frozen=True)
class HeadcountRecord:
    headcount: int | None
    plates_received: int = 0


@dataclass(frozen=True)
class SiteSnapshot:
    """A Site as matching sees it, with today's Headcounts and load."""

    site_id: str
    org_id: str
    verified: bool  # the Organization is Verified
    active: bool
    diets: frozenset[str]
    can_reheat: bool
    capacity: int
    meal_services: tuple[MealService, ...]
    offers_paused_until: datetime | None = None
    headcounts: Mapping[tuple[date, str], HeadcountRecord] = field(default_factory=dict)
    volunteers_available: int = 0
    plates_recent: int = 0  # Plates received in the fairness window
    reliability: float = 0.0


@dataclass(frozen=True)
class TravelLeg:
    """Route pickup → Site."""

    distance_km: float
    minutes: int


@dataclass(frozen=True)
class Candidate:
    site: SiteSnapshot
    slot: MealServiceSlot | None  # Meal Service the food counts for
    need: Need
    travel: TravelLeg
    expected_arrival: datetime
    margin_minutes: int
    cautions: tuple[str, ...]
    allowed_dish_ids: tuple[str, ...]

    @property
    def caution(self) -> bool:
        return bool(self.cautions)


@dataclass(frozen=True)
class ScoredCandidate:
    candidate: Candidate
    score: float
    factors: Mapping[str, float]
    reasons: tuple[Reason, ...]
    match_reason: Mapping[str, Any]

    @property
    def caution(self) -> bool:
        return self.candidate.caution


def _allowed_dishes(food: FoodToMatch, site: SiteSnapshot) -> tuple[str, ...]:
    return tuple(d.dish_id for d in food.dishes if d.diet in site.diets)


def candidates(
    food: FoodToMatch,
    sites: Sequence[SiteSnapshot],
    travel: Mapping[str, TravelLeg],
    now: datetime,
    rules: MatchRules,
    *,
    radius_km: float | None = None,
    excluded_site_ids: Collection[str] = (),
) -> list[Candidate]:
    """Sites that can take this food before Safe-until, with target Meal Service and Need."""
    radius = rules.start_radius_km if radius_km is None else radius_km
    found = []
    for s in sites:
        leg = travel.get(s.site_id)
        allowed = _allowed_dishes(food, s)
        if (
            s.site_id in excluded_site_ids
            or not (s.verified and s.active)
            or is_paused(s.offers_paused_until, now)
            or not allowed
            or (food.needs_reheat and not s.can_reheat)
            or leg is None
            or leg.distance_km > radius
        ):
            continue
        arrival = now + rules.pickup_estimate + timedelta(minutes=leg.minutes)
        if arrival >= food.safe_until:
            continue
        target = target_meal_service(
            s.meal_services,
            expected_arrival=arrival,
            safe_until=food.safe_until,
            serve_buffer=rules.serve_buffer,
        )
        slot = target or meal_service_at(s.meal_services, arrival)
        record = (
            s.headcounts.get((slot.date, slot.meal_service.meal_service_id))
            if slot is not None
            else None
        ) or HeadcountRecord(None, 0)
        cautions = []
        if arrival >= food.safe_until - rules.serve_buffer:
            cautions.append(CAUTION_LATE)
        if target is None:
            cautions.append(CAUTION_OUTSIDE_MEAL_TIMES)
        found.append(
            Candidate(
                site=s,
                slot=slot,
                need=need(
                    headcount=record.headcount,
                    plates_received=record.plates_received,
                    capacity=s.capacity,
                    estimate_fraction=rules.estimated_need_factor,
                ),
                travel=leg,
                expected_arrival=arrival,
                margin_minutes=int((food.safe_until - arrival).total_seconds() // 60),
                cautions=tuple(cautions),
                allowed_dish_ids=allowed,
            )
        )
    return found


def _raw_factors(c: Candidate) -> dict[str, float]:
    return {
        "need": c.need.need,
        "margin": c.margin_minutes,
        "travel": c.travel.minutes,
        "volunteers": c.site.volunteers_available,
        "fairness": c.site.plates_recent,
        "reliability": c.site.reliability,
    }


def score(cands: Sequence[Candidate], rules: MatchRules) -> list[ScoredCandidate]:
    """Match Score per Site, ranked: non-Caution first, then score, then site id."""
    raw = [_raw_factors(c) for c in cands]
    scored = []
    for c, values in zip(cands, raw, strict=True):
        factors = {}
        for f in FACTORS:
            column = [r[f] for r in raw]
            lo, hi = min(column), max(column)
            if hi == lo:
                factors[f] = 1.0
            elif f in _LOWER_IS_BETTER:
                factors[f] = round((hi - values[f]) / (hi - lo), 4)
            else:
                factors[f] = round((values[f] - lo) / (hi - lo), 4)
        total = round(sum(rules.weights[f] * factors[f] for f in FACTORS), 4)
        match_reason = {
            "distanceKm": round(c.travel.distance_km, 1),
            "travelMin": c.travel.minutes,
            "need": c.need.need,
            "marginMin": c.margin_minutes,
        }
        reasons = [Reason("MATCH_REASON", MappingProxyType(dict(match_reason)))]
        if c.need.estimated:
            reasons.append(Reason("NEED_ESTIMATED"))
        reasons += [Reason(code) for code in c.cautions]
        scored.append(
            ScoredCandidate(
                candidate=c,
                score=total,
                factors=MappingProxyType(factors),
                reasons=tuple(reasons),
                match_reason=MappingProxyType(match_reason),
            )
        )
    return sorted(scored, key=lambda s: (s.caution, -s.score, s.candidate.site.site_id))
