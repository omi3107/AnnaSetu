"""Seam 1: `reassess` at pickup can only move Safe-until earlier (D85, criteria 15-16)."""

from datetime import datetime, timedelta, timezone

import pytest

from annasetu.config.loader import load_config
from annasetu.domain.safety import Dish, SafetyRules, assess, reassess

IST = timezone(timedelta(hours=5, minutes=30))


def at(hhmm: str) -> datetime:
    h, m = map(int, hhmm.split(":"))
    return datetime(2026, 12, 19, h, m, tzinfo=IST)


@pytest.fixture(scope="module")
def rules() -> SafetyRules:
    cfg = load_config("safety_rules_v1")
    return SafetyRules.from_data(cfg.version, cfg.data)


DAL = Dish("dal", ("DAL",))
ROTI = Dish("roti", ("ROTI_BREAD",))


def confirmed(rules, dishes, holding="HOT", cooked="18:00"):
    return assess(
        dishes,
        holding_state=holding,
        cooked_at=None if cooked is None else at(cooked),
        on_display=False,
        now=at("18:30"),
        rules=rules,
    )


def test_criterion_15_room_temp_at_pickup_moves_safe_until_earlier(rules):
    previous = confirmed(rules, [DAL, ROTI])
    r = reassess(previous, [DAL, ROTI], "ROOM_TEMP", on_display=False, now=at("19:00"), rules=rules)
    assert r.shortened is True
    assert r.previous_safe_until == at("22:00")
    assert r.assessment.safe_until == at("20:00")
    assert r.assessment.set_by == "dal"
    assert r.assessment.verdict == "CAUTION"
    assert r.assessment.assessed_at == at("19:00")


def test_criterion_16_later_safe_until_is_never_applied(rules):
    previous = confirmed(rules, [DAL], holding="ROOM_TEMP")
    r = reassess(previous, [DAL], "CHILLED", on_display=False, now=at("19:00"), rules=rules)
    assert r.shortened is False
    assert r.assessment.safe_until == at("20:00")
    assert r.assessment.set_by == "dal"


def test_holding_state_applies_to_every_dish_even_with_own_state(rules):
    previous = confirmed(rules, [Dish("dal", ("DAL",), "CHILLED")])
    r = reassess(
        previous,
        [Dish("dal", ("DAL",), "CHILLED")],
        "ROOM_TEMP",
        on_display=False,
        now=at("19:00"),
        rules=rules,
    )
    assert r.assessment.safe_until == at("20:00")


def test_unchanged_when_same_holding_state(rules):
    previous = confirmed(rules, [DAL])
    r = reassess(previous, [DAL], "HOT", on_display=False, now=at("19:00"), rules=rules)
    assert r.shortened is False and r.assessment.safe_until == previous.safe_until


def test_assumed_cooked_time_stays_the_one_from_listing(rules):
    previous = confirmed(rules, [DAL], cooked=None)  # assumed 16:30
    r = reassess(previous, [DAL], "HOT", on_display=False, now=at("20:00"), rules=rules)
    assert r.assessment.cooked_at == at("16:30")
    assert r.assessment.safe_until == at("20:30")
    assert "COOKED_TIME_ASSUMED" in [x.code for x in r.assessment.reasons]


def test_already_expired_listing_stays_expired(rules):
    previous = confirmed(rules, [DAL], holding="ROOM_TEMP")
    r = reassess(previous, [DAL], "HOT", on_display=False, now=at("20:15"), rules=rules)
    assert r.assessment.expired is True and r.assessment.verdict == "UNSAFE"
    assert r.assessment.safe_until == at("20:00") and r.shortened is False


def test_shortened_into_the_past_becomes_expired(rules):
    previous = confirmed(rules, [DAL])
    r = reassess(previous, [DAL], "ROOM_TEMP", on_display=False, now=at("20:30"), rules=rules)
    assert r.shortened is True and r.assessment.expired is True


def test_low_time_left_uses_the_kept_safe_until(rules):
    previous = confirmed(rules, [DAL], holding="ROOM_TEMP")
    r = reassess(previous, [DAL], "CHILLED", on_display=False, now=at("19:30"), rules=rules)
    assert "LOW_TIME_LEFT" in [x.code for x in r.assessment.reasons]


def test_snapshot_round_trips_for_reassess_from_storage(rules):
    previous = confirmed(rules, [DAL], cooked=None)
    from annasetu.domain.safety import Assessment

    assert Assessment.from_dict(previous.to_dict()) == previous
