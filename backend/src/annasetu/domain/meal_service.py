"""Meal Services and Need (site-ops spec, D92, D87).

A Site serves food in Meal Services: named daily windows in India time
(e.g. Dinner 19:00–01:00). A window may cross midnight and belongs to the date
it starts. Need = that Meal Service's Headcount − Plates received; with no
Headcount, capacity × 0.7 − Plates received, flagged estimated.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from typing import Any

IST = timezone(timedelta(hours=5, minutes=30), "IST")
_DAY = 24 * 60


class MealServiceError(ValueError):
    pass


@dataclass(frozen=True)
class MealService:
    meal_service_id: str
    name: str
    start: time
    end: time

    @property
    def crosses_midnight(self) -> bool:
        return self.end <= self.start


@dataclass(frozen=True)
class MealServiceSlot:
    """One Meal Service on one date, with its real start and end."""

    meal_service: MealService
    date: date
    starts_at: datetime
    ends_at: datetime
    in_progress: bool = False


@dataclass(frozen=True)
class Need:
    need: int
    estimated: bool


def _slot(service: MealService, day: date) -> MealServiceSlot:
    starts_at = datetime.combine(day, service.start, IST)
    end_day = day + timedelta(days=1) if service.crosses_midnight else day
    return MealServiceSlot(service, day, starts_at, datetime.combine(end_day, service.end, IST))


def _slots_around(services: Sequence[MealService], moment: datetime) -> list[MealServiceSlot]:
    today = moment.astimezone(IST).date()
    days = [today + timedelta(days=n) for n in range(-2, 3)]
    return sorted((_slot(s, d) for d in days for s in services), key=lambda s: s.starts_at)


def parse_meal_services(rows: Sequence[Mapping[str, Any]] | None) -> tuple[MealService, ...]:
    """Meal Services as stored on a Site (`mealServiceId`, `name`, `start`/`end` HH:MM)."""
    return tuple(
        MealService(
            m["mealServiceId"],
            m.get("name", ""),
            time.fromisoformat(m["start"]),
            time.fromisoformat(m["end"]),
        )
        for m in rows or ()
    )


def meal_service_at(services: Sequence[MealService], t: datetime) -> MealServiceSlot | None:
    """The Meal Service in progress at `t`, else the next one to start."""
    for slot in _slots_around(services, t):
        if slot.starts_at <= t < slot.ends_at:
            return MealServiceSlot(slot.meal_service, slot.date, slot.starts_at, slot.ends_at, True)
        if slot.starts_at > t:
            return slot
    return None


def need(
    *,
    headcount: int | None,
    plates_received: int,
    capacity: int,
    estimate_fraction: float,
) -> Need:
    """Headcount − Plates received (never below 0); estimated when Headcount is missing."""
    if headcount is None:
        return Need(max(0, int(capacity * estimate_fraction) - plates_received), True)
    return Need(max(0, headcount - plates_received), False)


def target_meal_service(
    services: Sequence[MealService],
    *,
    expected_arrival: datetime,
    safe_until: datetime,
    serve_buffer: timedelta,
) -> MealServiceSlot | None:
    """In progress at arrival, else the next starting before Safe-until − buffer, else None."""
    slot = meal_service_at(services, expected_arrival)
    if slot is None:
        return None
    if slot.in_progress or slot.starts_at < safe_until - serve_buffer:
        return slot
    return None


def pause_until(services: Sequence[MealService], now: datetime) -> datetime:
    """When "Pause Offers" ends: the first Meal Service of the next Meal Service day.

    The current Meal Service day is the date of the last Meal Service that has started.
    """
    slots = _slots_around(services, now)
    started = [s for s in slots if s.starts_at <= now]
    if not started:
        return now + timedelta(days=1)
    current_day = started[-1].date
    return next(s.starts_at for s in slots if s.date > current_day)


def is_paused(offers_paused_until: datetime | None, now: datetime) -> bool:
    return offers_paused_until is not None and now < offers_paused_until


def _minutes(t: time) -> int:
    return t.hour * 60 + t.minute


def validate_meal_services(services: Sequence[MealService]) -> None:
    """Reject empty windows, duplicate ids and overlapping windows (criterion 10)."""
    ids = [s.meal_service_id for s in services]
    if len(ids) != len(set(ids)):
        raise MealServiceError("duplicate mealServiceId")
    spans = []
    for s in services:
        if s.start == s.end:
            raise MealServiceError(f"{s.name}: empty window")
        start = _minutes(s.start)
        end = _minutes(s.end) + (_DAY if s.crosses_midnight else 0)
        spans.append((start, end, s.name))
    for i, (a_start, a_end, a_name) in enumerate(spans):
        for b_start, b_end, b_name in spans[i + 1 :]:
            for shift in (-_DAY, 0, _DAY):
                if a_start < b_end + shift and b_start + shift < a_end:
                    raise MealServiceError(f"{a_name} and {b_name} overlap")


def service_day(services: Sequence[MealService], now: datetime) -> date:
    """The Meal Service day a Site works on now: the date of the Meal Service in
    progress, else of the next one (00:30 after a 19:00–01:00 Dinner → that Dinner's date)."""
    slot = meal_service_at(services, now)
    return slot.date if slot else now.astimezone(IST).date()
