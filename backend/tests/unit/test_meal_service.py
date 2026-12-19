"""Meal Service and Need rules (site-ops spec, D92, D87; criteria 1–6, 10)."""

from datetime import date, datetime, time, timedelta

import pytest

from annasetu.domain.meal_service import (
    IST,
    MealService,
    MealServiceError,
    is_paused,
    meal_service_at,
    need,
    pause_until,
    service_day,
    target_meal_service,
    validate_meal_services,
)

LUNCH = MealService("ms-lunch", "Lunch", time(12, 0), time(15, 0))
DINNER = MealService("ms-dinner", "Dinner", time(19, 0), time(22, 0))
NIGHT_DINNER = MealService("ms-night", "Dinner", time(19, 0), time(1, 0))
KITCHEN = [LUNCH, DINNER]
SHELTER = [NIGHT_DINNER]


def at(day, hh, mm=0):
    return datetime(2026, 12, day, hh, mm, tzinfo=IST)


# --- meal_service_at ---------------------------------------------------------


@pytest.mark.parametrize(
    ("services", "moment", "expected_id", "expected_date", "in_progress"),
    [
        # criterion 1: 00:30 on 19 Dec belongs to Dinner of 18 Dec
        (SHELTER, at(19, 0, 30), "ms-night", date(2026, 12, 18), True),
        (SHELTER, at(18, 19, 0), "ms-night", date(2026, 12, 18), True),
        # end is exclusive: 01:00 → next Dinner (19 Dec)
        (SHELTER, at(19, 1, 0), "ms-night", date(2026, 12, 19), False),
        # criterion 2: between Lunch and Dinner → Dinner that day
        (KITCHEN, at(18, 16, 30), "ms-dinner", date(2026, 12, 18), False),
        (KITCHEN, at(18, 13, 0), "ms-lunch", date(2026, 12, 18), True),
        (KITCHEN, at(18, 8, 0), "ms-lunch", date(2026, 12, 18), False),
        # after the last service of the day → tomorrow's first
        (KITCHEN, at(18, 23, 0), "ms-lunch", date(2026, 12, 19), False),
    ],
)
def test_meal_service_at(services, moment, expected_id, expected_date, in_progress):
    slot = meal_service_at(services, moment)
    assert (slot.meal_service.meal_service_id, slot.date, slot.in_progress) == (
        expected_id,
        expected_date,
        in_progress,
    )


def test_meal_service_at_accepts_utc_times():
    moment = at(19, 0, 30).astimezone(datetime.now().astimezone().tzinfo)
    assert meal_service_at(SHELTER, moment).date == date(2026, 12, 18)


def test_meal_service_at_with_no_services_is_none():
    assert meal_service_at([], at(18, 12)) is None


def test_slot_window_crosses_midnight():
    slot = meal_service_at(SHELTER, at(18, 20))
    assert (slot.starts_at, slot.ends_at) == (at(18, 19), at(19, 1))


# --- need ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("headcount", "received", "capacity", "expected"),
    [
        (80, 30, 100, (50, False)),  # criterion 3
        (None, 0, 100, (70, True)),  # criterion 4
        (None, 30, 100, (40, True)),
        (None, 0, 55, (38, True)),  # 38.5 rounds down
        (0, 0, 100, (0, False)),  # Headcount 0 is real, not missing
        (80, 95, 100, (0, False)),  # over-delivered → 0
        (None, 90, 100, (0, True)),
    ],
)
def test_need(headcount, received, capacity, expected):
    result = need(
        headcount=headcount,
        plates_received=received,
        capacity=capacity,
        estimate_fraction=0.7,
    )
    assert (result.need, result.estimated) == expected


def test_need_estimate_fraction_comes_from_rules():
    result = need(headcount=None, plates_received=0, capacity=100, estimate_fraction=0.5)
    assert result.need == 50


# --- target_meal_service -----------------------------------------------------


@pytest.mark.parametrize(
    ("services", "arrival", "safe_until", "expected"),
    [
        # in progress at arrival
        (SHELTER, at(18, 20), at(18, 21), ("ms-night", date(2026, 12, 18))),
        (SHELTER, at(19, 0, 30), at(19, 2), ("ms-night", date(2026, 12, 18))),
        # next starts before Safe-until − 30 min
        (KITCHEN, at(18, 16), at(18, 20), ("ms-dinner", date(2026, 12, 18))),
        # criterion 5: 16:00 arrival, Safe-until 18:00, Dinner 19:00 → none
        (SHELTER, at(18, 16), at(18, 18), None),
        # starts exactly at Safe-until − 30 → not before → none
        (SHELTER, at(18, 16), at(18, 19, 30), None),
        (SHELTER, at(18, 16), at(18, 19, 31), ("ms-night", date(2026, 12, 18))),
        ([], at(18, 16), at(18, 20), None),
    ],
)
def test_target_meal_service(services, arrival, safe_until, expected):
    slot = target_meal_service(
        services,
        expected_arrival=arrival,
        safe_until=safe_until,
        serve_buffer=timedelta(minutes=30),
    )
    got = None if slot is None else (slot.meal_service.meal_service_id, slot.date)
    assert got == expected


def test_target_serve_buffer_comes_from_rules():
    slot = target_meal_service(
        SHELTER,
        expected_arrival=at(18, 16),
        safe_until=at(18, 19, 10),
        serve_buffer=timedelta(minutes=5),
    )
    assert slot is not None


# --- pause ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("services", "now", "expected"),
    [
        # paused during Dinner of 18 Dec → resumes at Dinner of 19 Dec
        (SHELTER, at(18, 20), at(19, 19)),
        (SHELTER, at(19, 0, 30), at(19, 19)),
        # between services: the current Meal Service day is the last one started
        (SHELTER, at(19, 2), at(19, 19)),
        (KITCHEN, at(18, 16), at(19, 12)),
        (KITCHEN, at(18, 8), at(18, 12)),  # before the day's first → today's first
        (KITCHEN, at(18, 23), at(19, 12)),
    ],
)
def test_pause_until_next_meal_service_day(services, now, expected):
    assert pause_until(services, now) == expected


def test_pause_until_with_no_services_is_one_day():
    assert pause_until([], at(18, 20)) == at(19, 20)


@pytest.mark.parametrize(
    ("paused_until", "now", "expected"),
    [
        (None, at(18, 20), False),
        (at(19, 19), at(18, 20), True),
        (at(19, 19), at(19, 19), False),  # criterion 6: auto-resume
        (at(19, 19), at(19, 20), False),
    ],
)
def test_is_paused(paused_until, now, expected):
    assert is_paused(paused_until, now) is expected


# --- validation (criterion 10) ----------------------------------------------


@pytest.mark.parametrize(
    "services",
    [
        KITCHEN,
        SHELTER,
        [MealService("a", "Breakfast", time(7), time(9)), *KITCHEN],
        [MealService("a", "Breakfast", time(1), time(3)), NIGHT_DINNER],
        [
            MealService("a", "Lunch", time(12), time(15)),
            MealService("b", "Snack", time(15), time(16)),
        ],
    ],
)
def test_valid_meal_services(services):
    validate_meal_services(services)


@pytest.mark.parametrize(
    ("services", "reason"),
    [
        ([LUNCH, MealService("b", "Snack", time(14), time(16))], "overlap"),
        ([NIGHT_DINNER, MealService("b", "Late", time(0, 30), time(2))], "overlap"),
        ([NIGHT_DINNER, MealService("b", "Supper", time(21), time(23))], "overlap"),
        ([MealService("a", "X", time(12), time(12))], "empty"),
        ([LUNCH, MealService("ms-lunch", "Dinner", time(19), time(22))], "duplicate"),
    ],
)
def test_invalid_meal_services(services, reason):
    with pytest.raises(MealServiceError, match=reason):
        validate_meal_services(services)


# --- service_day (Site home "today") ------------------------------------------


@pytest.mark.parametrize(
    ("services", "moment", "expected"),
    [
        (SHELTER, at(19, 0, 30), date(2026, 12, 18)),  # still tonight's Dinner
        (SHELTER, at(19, 2, 0), date(2026, 12, 19)),  # next Dinner is today
        (KITCHEN, at(18, 16, 0), date(2026, 12, 18)),  # between Lunch and Dinner
        (KITCHEN, at(18, 23, 0), date(2026, 12, 19)),  # next is tomorrow's Lunch
    ],
)
def test_service_day_is_the_date_of_the_current_or_next_meal_service(services, moment, expected):
    assert service_day(services, moment) == expected


def test_service_day_without_meal_services_is_the_ist_date():
    assert service_day([], at(18, 23, 30)) == date(2026, 12, 18)
