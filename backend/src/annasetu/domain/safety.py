"""Food Safety Engine: Safety Rules → Verdict, Reasons, Safe-until (D5, D7, D85).

Pure: no AWS, no clock. The caller passes `now` and the loaded Safety Rules.
The riskiest Dish decides Safe-until; missing information is replaced by the
worst case and a Reason says so. The Verdict never blocks anything (D6, D10).
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from types import MappingProxyType
from typing import Any

from annasetu.domain.timefmt import iso_utc

SAFE, CAUTION, UNSAFE = "SAFE", "CAUTION", "UNSAFE"
VERDICTS = (SAFE, CAUTION, UNSAFE)
RISK_LEVELS = ("LOW", "HIGH")


class SafetyRulesError(ValueError):
    """The Safety Rules file is incomplete or inconsistent."""


class InvalidSafetyInput(ValueError):
    """Input the rules cannot judge, e.g. Cooked Time in the future (`400 VALIDATION`)."""


@dataclass(frozen=True)
class Reason:
    """A Reason code plus params; UI text comes from i18n (D82)."""

    code: str
    params: Mapping[str, Any] = field(default_factory=lambda: MappingProxyType({}))

    def to_dict(self) -> dict[str, Any]:
        return {"code": self.code, "params": dict(self.params)}


def _reason(code: str, **params: Any) -> Reason:
    return Reason(code, MappingProxyType(params))


@dataclass(frozen=True)
class Dish:
    """What the rules need from a Dish. `holding_state` None = Listing default."""

    name: str
    food_categories: tuple[str, ...] = ()
    holding_state: str | None = None


@dataclass(frozen=True)
class SafetyRules:
    version: str
    limits_minutes: Mapping[str, Mapping[str, int]]
    categories: Mapping[str, str]
    discard_categories: frozenset[str]
    discard_keywords: tuple[str, ...]
    assumed_cooked_hours: float
    default_holding_state: str
    default_category: str
    assumed_on_display: bool
    caution_minutes_left: int
    clock_half_fraction: float
    clock_minutes_before: int

    @classmethod
    def from_data(cls, version: str, data: Mapping[str, Any]) -> "SafetyRules":
        try:
            states = list(data["holdingStates"])
            limits = {s: {r: int(data["limitsMinutes"][s][r]) for r in RISK_LEVELS} for s in states}
            categories = dict(data["foodCategories"])
            discard = data["discardList"]
            worst = data["worstCase"]
            rules = cls(
                version=version,
                limits_minutes=MappingProxyType(limits),
                categories=MappingProxyType(categories),
                discard_categories=frozenset(discard["categories"]),
                discard_keywords=tuple(
                    _normalise(k) for words in discard["nameKeywords"].values() for k in words
                ),
                assumed_cooked_hours=float(worst["cookedHoursBeforeListing"]),
                default_holding_state=worst["holdingState"],
                default_category=worst["foodCategory"],
                assumed_on_display=bool(worst["onDisplay"]),
                caution_minutes_left=int(data["cautionMinutesLeft"]),
                clock_half_fraction=float(data["clockAlerts"]["halfFraction"]),
                clock_minutes_before=int(data["clockAlerts"]["minutesBefore"]),
            )
        except (KeyError, TypeError, ValueError) as e:
            raise SafetyRulesError(f"Safety Rules {version}: missing or bad field ({e})") from e
        if any(level not in RISK_LEVELS for level in categories.values()):
            raise SafetyRulesError(f"Safety Rules {version}: risk level must be LOW or HIGH")
        if rules.default_category not in categories or not rules.discard_categories <= set(
            categories
        ):
            raise SafetyRulesError(f"Safety Rules {version}: unknown Food Category referenced")
        if rules.default_holding_state not in limits:
            raise SafetyRulesError(f"Safety Rules {version}: unknown default Holding State")
        return rules

    def limit_minutes(self, holding_state: str, category: str) -> int:
        return self.limits_minutes[holding_state][self.categories[category]]

    def is_high_risk(self, category: str) -> bool:
        return self.categories[category] == "HIGH"

    def on_discard_list(self, dish: "Dish", categories: Sequence[str]) -> bool:
        if any(c in self.discard_categories for c in categories):
            return True
        name = _normalise(dish.name)
        return any(k in name for k in self.discard_keywords)


def _normalise(text: str) -> str:
    return " ".join(text.casefold().split())


@dataclass(frozen=True)
class Assessment:
    """A Verdict snapshot (D85): stored at confirm and at each Reassessment."""

    verdict: str
    reasons: tuple[Reason, ...]
    safe_until: datetime
    set_by: str
    expired: bool
    rules_version: str
    assessed_at: datetime
    cooked_at: datetime  # effective: the assumed time when Cooked Time is unknown
    cooked_at_assumed: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "verdict": self.verdict,
            "reasons": [r.to_dict() for r in self.reasons],
            "safeUntil": iso_utc(self.safe_until),
            "setBy": self.set_by,
            "expired": self.expired,
            "rulesVersion": self.rules_version,
            "assessedAt": iso_utc(self.assessed_at),
            "cookedAt": iso_utc(self.cooked_at),
            "cookedAtAssumed": self.cooked_at_assumed,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> "Assessment":
        return cls(
            verdict=raw["verdict"],
            reasons=tuple(
                Reason(r["code"], MappingProxyType(dict(r.get("params") or {})))
                for r in raw["reasons"]
            ),
            safe_until=datetime.fromisoformat(raw["safeUntil"]),
            set_by=raw["setBy"],
            expired=bool(raw["expired"]),
            rules_version=raw["rulesVersion"],
            assessed_at=datetime.fromisoformat(raw["assessedAt"]),
            cooked_at=datetime.fromisoformat(raw["cookedAt"]),
            cooked_at_assumed=bool(raw["cookedAtAssumed"]),
        )


@dataclass(frozen=True)
class Reassessment:
    assessment: Assessment
    shortened: bool
    previous_safe_until: datetime


def assess(
    dishes: Sequence[Dish],
    *,
    holding_state: str | None,
    cooked_at: datetime | None,
    on_display: bool | None,
    now: datetime,
    rules: SafetyRules,
    listed_at: datetime | None = None,
) -> Assessment:
    """Judge a Listing. `cooked_at` None = Donor said "not sure"; it is assumed
    `rules.assumed_cooked_hours` before `listed_at` (default `now`)."""
    if not dishes:
        raise InvalidSafetyInput("A Listing needs at least one Dish to assess")
    if cooked_at is not None and cooked_at > now:
        raise InvalidSafetyInput("Cooked Time cannot be in the future")
    assumed = cooked_at is None
    effective = cooked_at or (listed_at or now) - timedelta(hours=rules.assumed_cooked_hours)
    return _judge(
        dishes,
        holding_state=holding_state,
        cooked_at=effective,
        cooked_at_assumed=assumed,
        on_display=on_display,
        now=now,
        rules=rules,
    )


def reassess(
    previous: Assessment,
    dishes: Sequence[Dish],
    holding_state: str,
    *,
    on_display: bool | None,
    now: datetime,
    rules: SafetyRules,
) -> Reassessment:
    """Re-run the rules with the Volunteer's Holding State for the whole Listing
    (D85). Safe-until is the earlier of the old and new one: never later."""
    whole_listing = [Dish(d.name, d.food_categories, None) for d in dishes]
    if not whole_listing:
        raise InvalidSafetyInput("A Listing needs at least one Dish to assess")
    new = _judge(
        whole_listing,
        holding_state=holding_state,
        cooked_at=previous.cooked_at,
        cooked_at_assumed=previous.cooked_at_assumed,
        on_display=on_display,
        now=now,
        rules=rules,
        cap=(previous.safe_until, previous.set_by),
    )
    return Reassessment(
        assessment=new,
        shortened=new.safe_until < previous.safe_until,
        previous_safe_until=previous.safe_until,
    )


def _judge(
    dishes: Sequence[Dish],
    *,
    holding_state: str | None,
    cooked_at: datetime,
    cooked_at_assumed: bool,
    on_display: bool | None,
    now: datetime,
    rules: SafetyRules,
    cap: tuple[datetime, str] | None = None,
) -> Assessment:
    unsafe: list[Reason] = []
    caution: list[Reason] = []

    if cooked_at_assumed:
        caution.append(
            _reason(
                "COOKED_TIME_ASSUMED",
                hours=_number(rules.assumed_cooked_hours),
                assumedAt=iso_utc(cooked_at),
            )
        )
    if holding_state is not None and holding_state not in rules.limits_minutes:
        raise InvalidSafetyInput(f"Unknown Holding State {holding_state!r}")

    assumed_holding: list[str] = []
    earliest: tuple[datetime, str] | None = None
    for dish in dishes:
        state = dish.holding_state or holding_state
        if state is None:
            state = rules.default_holding_state
            assumed_holding.append(dish.name)
        elif state not in rules.limits_minutes:
            raise InvalidSafetyInput(f"Unknown Holding State {state!r} for {dish.name}")

        known = [c for c in dish.food_categories if c in rules.categories]
        if len(known) < len(dish.food_categories) or not known:
            caution.append(_reason("CATEGORY_ASSUMED", dish=dish.name))
            known.append(rules.default_category)
        elif rules.default_category in known:
            caution.append(_reason("CATEGORY_OTHER", dish=dish.name))

        if rules.on_discard_list(dish, known):
            unsafe.append(_reason("DISCARD_LIST", dish=dish.name))
        if state == "ROOM_TEMP" and any(rules.is_high_risk(c) for c in known):
            caution.append(_reason("HIGH_RISK_ROOM_TEMP", dish=dish.name))

        limit = min(rules.limit_minutes(state, c) for c in known)
        until = cooked_at + timedelta(minutes=limit)
        if earliest is None or until < earliest[0]:
            earliest = (until, dish.name)

    assert earliest is not None
    if cap is not None and cap[0] < earliest[0]:
        earliest = cap
    safe_until, set_by = earliest

    if assumed_holding:
        caution.insert(
            1 if cooked_at_assumed else 0,
            _reason("HOLDING_STATE_ASSUMED", dishes=assumed_holding),
        )
    if on_display is None:
        if rules.assumed_on_display:
            caution.append(_reason("ON_DISPLAY_ASSUMED"))
    elif on_display:
        caution.append(_reason("ON_DISPLAY"))

    expired = now >= safe_until
    if expired:
        unsafe.append(_reason("EXPIRED"))
    else:
        minutes_left = int((safe_until - now).total_seconds() // 60)
        if minutes_left < rules.caution_minutes_left:
            caution.append(_reason("LOW_TIME_LEFT", minutes=minutes_left))

    verdict = UNSAFE if unsafe else CAUTION if caution else SAFE
    return Assessment(
        verdict=verdict,
        reasons=(*unsafe, *caution, _reason("SET_BY", dish=set_by)),
        safe_until=safe_until,
        set_by=set_by,
        expired=expired,
        rules_version=rules.version,
        assessed_at=now,
        cooked_at=cooked_at,
        cooked_at_assumed=cooked_at_assumed,
    )


def _number(value: float) -> int | float:
    return int(value) if float(value).is_integer() else value
