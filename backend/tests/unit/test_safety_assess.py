"""Seam 1: the pure Safety Rules engine `assess` (food-safety spec, D85).

Times are IST wall-clock in the spec; tests use a fixed date in UTC+05:30.
"""

import json
from datetime import datetime, timedelta, timezone

import pytest

from annasetu.config.loader import load_config
from annasetu.domain.safety import (
    Dish,
    InvalidSafetyInput,
    SafetyRules,
    SafetyRulesError,
    assess,
)

IST = timezone(timedelta(hours=5, minutes=30))


def at(hhmm: str) -> datetime:
    h, m = map(int, hhmm.split(":"))
    return datetime(2026, 12, 19, h, m, tzinfo=IST)


@pytest.fixture(scope="module")
def rules() -> SafetyRules:
    cfg = load_config("safety_rules_v1")
    return SafetyRules.from_data(cfg.version, cfg.data)


def codes(assessment):
    return [r.code for r in assessment.reasons]


def test_criterion_1_hot_dal_is_safe_for_4_hours(rules):
    a = assess(
        [Dish("dal", ("DAL",))],
        holding_state="HOT",
        cooked_at=at("18:00"),
        on_display=False,
        now=at("19:00"),
        rules=rules,
    )
    assert a.verdict == "SAFE"
    assert a.safe_until == at("22:00")
    assert a.set_by == "dal"
    assert a.rules_version == "safety_rules_v1"
    assert a.expired is False


def run(rules, dishes, *, holding="HOT", cooked="18:00", display=False, now="19:00", **kw):
    return assess(
        dishes,
        holding_state=holding,
        cooked_at=None if cooked is None else at(cooked),
        on_display=display,
        now=at(now),
        rules=rules,
        **kw,
    )


DAL = Dish("dal", ("DAL",))
ROTI = Dish("roti", ("ROTI_BREAD",))


@pytest.mark.parametrize(
    ("holding", "dish", "safe_until"),
    [
        ("HOT", ROTI, "22:00"),
        ("HOT", DAL, "22:00"),
        ("ROOM_TEMP", ROTI, "22:00"),
        ("ROOM_TEMP", DAL, "20:00"),
        ("CHILLED", ROTI, "06:00"),
        ("CHILLED", DAL, "06:00"),
    ],
)
def test_every_row_of_the_limits_table(rules, holding, dish, safe_until):
    a = run(rules, [dish], holding=holding, now="18:30")
    expected = at(safe_until) + (timedelta(days=1) if safe_until == "06:00" else timedelta())
    assert a.safe_until == expected


def test_criterion_2_dal_at_room_temp_is_caution_until_20(rules):
    a = run(rules, [DAL], holding="ROOM_TEMP")
    assert a.verdict == "CAUTION"
    assert a.safe_until == at("20:00")
    assert a.reasons[0].to_dict() == {"code": "HIGH_RISK_ROOM_TEMP", "params": {"dish": "dal"}}


def test_criterion_3_per_dish_holding_state_override(rules):
    a = run(rules, [Dish("roti", ("ROTI_BREAD",), "ROOM_TEMP"), DAL], holding="HOT")
    assert a.verdict == "SAFE"
    assert a.safe_until == at("22:00")


def test_riskiest_dish_sets_safe_until_and_is_named(rules):
    a = run(rules, [ROTI, Dish("kheer", ("MILK_SWEET",), "ROOM_TEMP")], holding="HOT")
    assert a.safe_until == at("20:00")
    assert a.set_by == "kheer"
    assert a.reasons[-1].to_dict() == {"code": "SET_BY", "params": {"dish": "kheer"}}


def test_multi_category_dish_uses_its_shortest_limit(rules):
    a = run(rules, [Dish("paneer paratha", ("ROTI_BREAD", "DAIRY"))], holding="ROOM_TEMP")
    assert a.safe_until == at("20:00")
    assert "HIGH_RISK_ROOM_TEMP" in codes(a)


def test_criterion_4_cut_fruit_is_on_the_discard_list(rules):
    a = run(rules, [DAL, Dish("fruit chaat", ("CUT_FRUIT_SALAD",))])
    assert a.verdict == "UNSAFE"
    assert a.reasons[0].to_dict() == {"code": "DISCARD_LIST", "params": {"dish": "fruit chaat"}}


@pytest.mark.parametrize(
    "name", ["Scrambled Egg", "scrambled  eggs on toast", "अंडा भुर्जी", "Anda Bhurji", "Hollandaise"]
)
def test_criterion_5_discard_list_names_in_english_and_hindi(rules, name):
    a = run(rules, [Dish(name, ("MEAT_FISH_EGG",))])
    assert a.verdict == "UNSAFE"
    assert "DISCARD_LIST" in codes(a)


def test_paneer_bhurji_is_not_on_the_discard_list(rules):
    assert "DISCARD_LIST" not in codes(run(rules, [Dish("paneer bhurji", ("DAIRY",))]))


def test_criterion_6_unknown_cooked_time_assumes_2h_before_listing(rules):
    a = run(rules, [DAL], cooked=None, now="21:00")
    assert a.safe_until == at("23:00")
    assert a.verdict == "CAUTION"
    assert a.cooked_at == at("19:00") and a.cooked_at_assumed is True
    reason = next(r for r in a.reasons if r.code == "COOKED_TIME_ASSUMED")
    assert dict(reason.params) == {"hours": 2, "assumedAt": "2026-12-19T13:30:00.000Z"}


def test_unknown_cooked_time_counts_from_listing_time_not_now(rules):
    a = run(rules, [DAL], cooked=None, now="21:30", listed_at=at("21:00"))
    assert a.safe_until == at("23:00")


def test_criterion_7_no_holding_state_uses_room_temperature_with_reason(rules):
    a = run(rules, [DAL, ROTI], holding=None)
    assert a.safe_until == at("20:00")
    assert a.verdict == "CAUTION"
    reason = next(r for r in a.reasons if r.code == "HOLDING_STATE_ASSUMED")
    assert list(reason.params["dishes"]) == ["dal", "roti"]


def test_holding_state_assumed_names_only_dishes_without_one(rules):
    a = run(rules, [Dish("dal", ("DAL",), "HOT"), ROTI], holding=None)
    reason = next(r for r in a.reasons if r.code == "HOLDING_STATE_ASSUMED")
    assert list(reason.params["dishes"]) == ["roti"]


def test_criterion_8_on_display_is_caution(rules):
    a = run(rules, [DAL], display=True)
    assert a.verdict == "CAUTION" and "ON_DISPLAY" in codes(a)


def test_on_display_unknown_assumes_worst_case(rules):
    a = run(rules, [DAL], display=None)
    assert a.verdict == "CAUTION" and "ON_DISPLAY_ASSUMED" in codes(a)


@pytest.mark.parametrize(
    ("categories", "code"),
    [((), "CATEGORY_ASSUMED"), (("SOUP",), "CATEGORY_ASSUMED"), (("OTHER",), "CATEGORY_OTHER")],
)
def test_unknown_or_other_category_is_high_risk_caution(rules, categories, code):
    a = run(rules, [Dish("mystery", categories)], holding="ROOM_TEMP")
    assert a.verdict == "CAUTION"
    assert code in codes(a)
    assert a.safe_until == at("20:00")


def test_criterion_9_less_than_60_min_left_is_caution(rules):
    a = run(rules, [DAL], now="21:01")
    assert a.verdict == "CAUTION"
    assert next(r for r in a.reasons if r.code == "LOW_TIME_LEFT").params["minutes"] == 59


def test_exactly_60_min_left_is_still_safe(rules):
    assert run(rules, [DAL], now="21:00").verdict == "SAFE"


def test_criterion_10_passed_safe_until_is_unsafe_and_expired(rules):
    a = run(rules, [DAL], now="22:30")
    assert a.verdict == "UNSAFE" and a.expired is True
    assert a.reasons[0].code == "EXPIRED"


def test_exactly_at_safe_until_counts_as_expired(rules):
    a = run(rules, [DAL], now="22:00")
    assert a.expired is True and a.verdict == "UNSAFE"


def test_discard_and_expired_reasons_come_first(rules):
    a = run(rules, [Dish("salad", ("CUT_FRUIT_SALAD",))], holding="ROOM_TEMP", now="23:00")
    assert codes(a)[:2] == ["DISCARD_LIST", "EXPIRED"]


def test_cooked_time_in_the_future_is_invalid(rules):
    with pytest.raises(InvalidSafetyInput):
        run(rules, [DAL], cooked="19:30", now="19:00")


def test_no_dishes_is_invalid(rules):
    with pytest.raises(InvalidSafetyInput):
        run(rules, [])


def test_snapshot_dict_for_storage(rules):
    d = run(rules, [DAL]).to_dict()
    assert d["verdict"] == "SAFE"
    assert d["safeUntil"] == "2026-12-19T16:30:00.000Z"
    assert d["rulesVersion"] == "safety_rules_v1"
    assert d["reasons"] == [{"code": "SET_BY", "params": {"dish": "dal"}}]


def test_criterion_18_new_rules_change_new_assessments_only(rules, tmp_path):
    old = run(rules, [DAL], holding="ROOM_TEMP")
    data = json.loads(json.dumps(dict(load_config("safety_rules_v1").data)))
    data["limitsMinutes"]["ROOM_TEMP"]["HIGH"] = 90
    (tmp_path / "safety_rules_v2.json").write_text(
        json.dumps({"version": "safety_rules_v2", **data}), "utf-8"
    )
    cfg = load_config("safety_rules_v2", config_dir=tmp_path)
    new = run(SafetyRules.from_data(cfg.version, cfg.data), [DAL], holding="ROOM_TEMP")

    assert (old.rules_version, old.safe_until) == ("safety_rules_v1", at("20:00"))
    assert (new.rules_version, new.safe_until) == ("safety_rules_v2", at("19:30"))


def test_rules_file_missing_a_limit_is_rejected():
    data = json.loads(json.dumps(dict(load_config("safety_rules_v1").data)))
    del data["limitsMinutes"]["CHILLED"]
    with pytest.raises(SafetyRulesError):
        SafetyRules.from_data("bad", data)
