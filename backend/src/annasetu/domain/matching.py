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
    default_city: str
    max_shares: int
    reply_max: timedelta
    reply_fraction: float
    reply_floor: timedelta
    lost_timer_grace: timedelta
    headcount_reminder_lead: timedelta = timedelta(hours=2)  # site-ops reminders (D92)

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
                default_city=str(d["defaultCity"]),
                max_shares=int(d["maxSharesPerRound"]),
                reply_max=timedelta(minutes=int(reply["maxMinutes"])),
                reply_fraction=float(reply["fractionOfTimeLeft"]),
                reply_floor=timedelta(minutes=int(reply["floorMinutes"])),
                lost_timer_grace=timedelta(seconds=int(d["lostTimerGraceSeconds"])),
                headcount_reminder_lead=timedelta(hours=float(d["headcountReminderHoursBefore"])),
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


# --- Share planning (D24, D74, D87) -------------------------------------------------

TOP_UP, DONOR_DECIDES = "TOP_UP", "DONOR_DECIDES"


@dataclass(frozen=True)
class ShareDish:
    dish_id: str
    ratio: float  # part of the whole Dish this Share holds
    indivisible: bool = False


@dataclass(frozen=True)
class PlannedShare:
    site_id: str
    org_id: str
    plates: int
    dishes: tuple[ShareDish, ...]
    caution: bool
    score: float
    factors: Mapping[str, float]
    match_reason: Mapping[str, Any]
    reasons: tuple[Reason, ...]
    meal_service_id: str | None
    meal_service_date: date | None
    expected_arrival: datetime
    is_top_up: bool = False


@dataclass(frozen=True)
class SharePlan:
    shares: tuple[PlannedShare, ...]
    remainder: int
    remainder_action: str | None  # TOP_UP (< min Share) or DONOR_DECIDES


def plan_shares(
    food: FoodToMatch,
    ranked: Sequence[ScoredCandidate],
    plates_to_place: int,
    rules: MatchRules,
    *,
    dish_fractions: Mapping[str, float] | None = None,
    is_top_up: bool = False,
) -> SharePlan:
    """Up to `max_shares` Shares from each Site's Need, best-ranked Site first.

    No Share above its Site's Need or under the min Share (or the whole amount
    when it is smaller); amounts under `never_split_under` go to one Site.
    `dish_fractions` = part of each Dish still unplaced (default: all of it).
    """
    max_shares = 1 if plates_to_place < rules.never_split_under else rules.max_shares
    smallest = min(rules.min_share_plates, plates_to_place)
    picked: list[tuple[ScoredCandidate, int]] = []
    remaining = plates_to_place
    for s in ranked:
        if len(picked) == max_shares or remaining == 0:
            break
        size = min(remaining, s.candidate.need.need)
        if size <= 0 or size < smallest:
            continue
        picked.append((s, size))
        remaining -= size

    fractions = dish_fractions or {}
    dishes: dict[str, list[ShareDish]] = {s.candidate.site.site_id: [] for s, _ in picked}
    for dish in food.dishes:
        takers = [(s, n) for s, n in picked if dish.dish_id in s.candidate.allowed_dish_ids]
        pool = sum(n for _, n in takers) + remaining
        available = fractions.get(dish.dish_id, 1.0)
        for s, n in takers:
            ratio = round(available * n / pool, 4)
            dishes[s.candidate.site.site_id].append(
                ShareDish(dish.dish_id, ratio, dish.indivisible)
            )

    shares = tuple(
        PlannedShare(
            site_id=s.candidate.site.site_id,
            org_id=s.candidate.site.org_id,
            plates=n,
            dishes=tuple(dishes[s.candidate.site.site_id]),
            caution=s.caution,
            score=s.score,
            factors=s.factors,
            match_reason=s.match_reason,
            reasons=s.reasons,
            meal_service_id=s.candidate.slot.meal_service.meal_service_id
            if s.candidate.slot
            else None,
            meal_service_date=s.candidate.slot.date if s.candidate.slot else None,
            expected_arrival=s.candidate.expected_arrival,
            is_top_up=is_top_up,
        )
        for s, n in picked
    )
    action = None
    if remaining:
        action = TOP_UP if remaining < rules.min_share_plates else DONOR_DECIDES
    return SharePlan(shares, remaining, action)


def reply_window(now: datetime, safe_until: datetime, rules: MatchRules) -> timedelta:
    """min(max, fraction of time left to Safe-until), never under the floor (D23, D87)."""
    left = max(safe_until - now, timedelta(0))
    window = min(rules.reply_max, left * rules.reply_fraction)
    return timedelta(seconds=int(max(window, rules.reply_floor).total_seconds()))


# --- Lifecycle (D75, D88) -------------------------------------------------------------

OFFERED, ACCEPTED, REJECTED = "OFFERED", "ACCEPTED", "REJECTED"
TIMED_OUT, WITHDRAWN, CANCELLED, COMPLETED = "TIMED_OUT", "WITHDRAWN", "CANCELLED", "COMPLETED"
SHARE_TRANSITIONS: Mapping[str, frozenset[str]] = MappingProxyType(
    {
        OFFERED: frozenset({ACCEPTED, REJECTED, TIMED_OUT, WITHDRAWN}),
        ACCEPTED: frozenset({COMPLETED, CANCELLED}),
    }
)
ACTIVE_SHARE_STATES = frozenset({OFFERED, ACCEPTED})
PLACED_SHARE_STATES = frozenset({ACCEPTED, COMPLETED})
ENDED_JOB_STATES = frozenset({"DELIVERED", "REJECTED_AT_PICKUP", "DISCARDED", "CANCELLED"})

LISTING_OPEN, LISTING_PARTLY_MATCHED = "OPEN", "PARTLY_MATCHED"
LISTING_MATCHED, LISTING_CLOSED, LISTING_WITHDRAWN = "MATCHED", "CLOSED", "WITHDRAWN"


@dataclass(frozen=True)
class ShareTally:
    """What the Listing state needs from a Share: its state and accepted Plates."""

    state: str
    plates_accepted: int = 0


class InvalidTransition(ValueError):
    code = "INVALID_TRANSITION"


def share_transition(state: str, new: str) -> str:
    if new not in SHARE_TRANSITIONS.get(state, frozenset()):
        raise InvalidTransition(f"Share cannot go from {state} to {new}")
    return new


def listing_state(
    plates: int,
    shares: Sequence[ShareTally],
    job_states: Sequence[str],
    discarded_plates: int,
    *,
    withdrawn: bool = False,
) -> str:
    """Listing state from its Shares and Jobs (D75). Withdrawn is the Donor's act."""
    if withdrawn:
        return LISTING_WITHDRAWN
    placed = sum(s.plates_accepted for s in shares if s.state in PLACED_SHARE_STATES)
    if placed + discarded_plates >= plates:
        ended = all(s.state not in ACTIVE_SHARE_STATES for s in shares) and all(
            j in ENDED_JOB_STATES for j in job_states
        )
        return LISTING_CLOSED if ended else LISTING_MATCHED
    return LISTING_PARTLY_MATCHED if placed else LISTING_OPEN
