"""Candidate Sites and Match Score (matching-offers spec, D87, D92; criteria 5–7, 16)."""

import json
from dataclasses import replace
from datetime import date, datetime, time, timedelta

import pytest

from annasetu.config.loader import load_config
from annasetu.domain.matching import (
    CAUTION_LATE,
    CAUTION_OUTSIDE_MEAL_TIMES,
    FoodToMatch,
    HeadcountRecord,
    MatchDish,
    MatchRules,
    MatchRulesError,
    SiteSnapshot,
    TravelLeg,
    candidates,
    score,
)
from annasetu.domain.meal_service import IST, MealService

RULES = MatchRules.from_config(load_config("match_rules_v1"))
NOW = datetime(2026, 12, 18, 17, 0, tzinfo=IST)
DINNER = MealService("ms-dinner", "Dinner", time(19), time(1))
TONIGHT = date(2026, 12, 18)

FOOD = FoodToMatch(
    listing_id="L1",
    plates=300,
    safe_until=datetime(2026, 12, 18, 21, 0, tzinfo=IST),
    needs_reheat=False,
    dishes=(MatchDish("rice", "VEG"), MatchDish("chicken", "NON_VEG")),
)


def site(site_id="A", **overrides):
    base = SiteSnapshot(
        site_id=site_id,
        org_id="O1",
        verified=True,
        active=True,
        diets=frozenset({"VEG", "NON_VEG"}),
        can_reheat=True,
        capacity=100,
        meal_services=(DINNER,),
        headcounts={(TONIGHT, "ms-dinner"): HeadcountRecord(80, 0)},
        volunteers_available=2,
        plates_recent=0,
    )
    return replace(base, **overrides)


def leg(minutes=20, km=4.0):
    return TravelLeg(distance_km=km, minutes=minutes)


def run(sites, travel=None, food=FOOD, **kwargs):
    travel = travel if travel is not None else {s.site_id: leg() for s in sites}
    return candidates(food, sites, travel, NOW, RULES, **kwargs)


# --- config ----------------------------------------------------------------------


def test_rules_come_from_versioned_config():
    assert RULES.version == "match_rules_v1"
    assert RULES.weights == {
        "need": 0.35,
        "margin": 0.25,
        "travel": 0.20,
        "volunteers": 0.10,
        "fairness": 0.10,
        "reliability": 0.0,
    }
    assert (RULES.start_radius_km, RULES.estimated_need_factor, RULES.fairness_days) == (10, 0.7, 7)
    assert RULES.serve_buffer == timedelta(minutes=30)
    assert RULES.pickup_estimate == timedelta(minutes=15)


def test_bad_config_is_rejected(tmp_path):
    data = json.loads(json.dumps(dict(load_config("match_rules_v1").data)))
    del data["weights"]["need"]
    (tmp_path / "match_rules_v9.json").write_text(json.dumps({"version": "v9", **data}))
    with pytest.raises(MatchRulesError):
        MatchRules.from_config(load_config("match_rules_v9", config_dir=tmp_path))


# --- filter ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("overrides", "food", "travel"),
    [
        ({"verified": False}, FOOD, leg()),
        ({"active": False}, FOOD, leg()),
        ({"offers_paused_until": NOW + timedelta(hours=2)}, FOOD, leg()),
        ({"diets": frozenset({"JAIN"})}, FOOD, leg()),
        ({"can_reheat": False}, replace(FOOD, needs_reheat=True), leg()),
        ({}, FOOD, None),  # no route
        ({}, FOOD, leg(km=10.5)),  # beyond the 10 km start radius
        # criterion 7: arrival 17:15 + 226 min = 21:01 > Safe-until 21:00
        ({}, FOOD, leg(minutes=226, km=9)),
        ({}, FOOD, leg(minutes=225, km=9)),  # arrival exactly at Safe-until
    ],
)
def test_filtered_out(overrides, food, travel):
    sites = [site(**overrides)]
    assert run(sites, travel={} if travel is None else {"A": travel}, food=food) == []


def test_pause_that_has_ended_does_not_filter():
    assert len(run([site(offers_paused_until=NOW)])) == 1


def test_site_needing_reheat_passes_when_it_can_reheat():
    assert len(run([site()], food=replace(FOOD, needs_reheat=True))) == 1


def test_excluded_sites_are_skipped():
    assert [c.site.site_id for c in run([site("A"), site("B")], excluded_site_ids={"A"})] == ["B"]


def test_radius_can_grow():
    assert len(run([site()], travel={"A": leg(km=25)}, radius_km=30)) == 1


def test_allowed_dishes_follow_the_site_diet():
    (c,) = run([site(diets=frozenset({"VEG"}))])
    assert c.allowed_dish_ids == ("rice",)


# --- target Meal Service and Need --------------------------------------------------


def test_candidate_carries_target_meal_service_need_and_arrival():
    (c,) = run([site(headcounts={(TONIGHT, "ms-dinner"): HeadcountRecord(80, 30)})])
    assert (c.slot.meal_service.meal_service_id, c.slot.date) == ("ms-dinner", TONIGHT)
    assert (c.need.need, c.need.estimated) == (50, False)
    assert c.expected_arrival == NOW + timedelta(minutes=35)
    assert c.margin_minutes == 205
    assert c.cautions == ()


def test_missing_headcount_gives_estimated_need_and_reason():  # criterion 5
    sites = [site(headcounts={(TONIGHT, "ms-dinner"): HeadcountRecord(None, 10)})]
    (c,) = run(sites)
    assert (c.need.need, c.need.estimated) == (60, True)
    (s,) = score([c], RULES)
    assert "NEED_ESTIMATED" in [r.code for r in s.reasons]


def test_no_headcount_record_is_estimated_from_capacity():
    (c,) = run([site(headcounts={})])
    assert (c.need.need, c.need.estimated) == (70, True)


def test_late_for_serving_is_caution():  # criterion 6: 21:00 − 30 min < arrival < 21:00
    (c,) = run([site()], travel={"A": leg(minutes=200, km=9)})
    assert c.cautions == (CAUTION_LATE,)


def test_outside_meal_times_is_caution():
    food = replace(FOOD, safe_until=datetime(2026, 12, 18, 19, 0, tzinfo=IST))
    (c,) = run([site()], food=food)
    assert CAUTION_OUTSIDE_MEAL_TIMES in c.cautions
    assert c.slot.meal_service.meal_service_id == "ms-dinner"  # Need still counted for Dinner


# --- score -------------------------------------------------------------------------


def test_factors_are_scaled_across_candidates_and_weighted():
    a = site("A", headcounts={(TONIGHT, "ms-dinner"): HeadcountRecord(80, 0)})
    b = site("B", headcounts={(TONIGHT, "ms-dinner"): HeadcountRecord(150, 0)})
    ranked = score(run([a, b]), RULES)
    assert [(s.candidate.site.site_id, s.score) for s in ranked] == [("B", 1.0), ("A", 0.65)]
    assert ranked[1].factors["need"] == 0.0
    assert ranked[0].factors["need"] == 1.0


def test_lower_travel_and_fewer_recent_plates_score_higher():
    a = site("A", plates_recent=200)
    b = site("B", plates_recent=0)
    ranked = score(run([a, b], travel={"A": leg(10), "B": leg(40)}), RULES)
    by_id = {s.candidate.site.site_id: s.factors for s in ranked}
    assert (by_id["A"]["travel"], by_id["B"]["travel"]) == (1.0, 0.0)
    assert (by_id["A"]["fairness"], by_id["B"]["fairness"]) == (0.0, 1.0)
    assert (by_id["A"]["margin"], by_id["B"]["margin"]) == (1.0, 0.0)


def test_caution_site_ranks_below_equal_non_caution_site():  # criterion 6
    ranked = score(run([site("A"), site("B")], travel={"A": leg(200, 9), "B": leg(20)}), RULES)
    assert [s.candidate.site.site_id for s in ranked] == ["B", "A"]
    assert ranked[1].caution


def test_caution_site_ranks_below_even_a_better_scoring_site():
    a = site("A", headcounts={(TONIGHT, "ms-dinner"): HeadcountRecord(200, 0)})
    ranked = score(run([a, site("B")], travel={"A": leg(200, 9), "B": leg(20)}), RULES)
    assert [s.candidate.site.site_id for s in ranked] == ["B", "A"]


def test_ties_break_by_site_id_and_runs_are_identical():  # criterion 16
    sites = [site("C"), site("A"), site("B")]
    first = score(run(sites), RULES)
    assert [s.candidate.site.site_id for s in first] == ["A", "B", "C"]
    assert first == score(run(list(reversed(sites))), RULES)


def test_match_reason_is_readable():
    (s,) = score(run([site()]), RULES)
    assert s.match_reason == {"distanceKm": 4.0, "travelMin": 20, "need": 80, "marginMin": 205}
    assert [r.code for r in s.reasons] == ["MATCH_REASON"]


def test_score_of_no_candidates_is_empty():
    assert score([], RULES) == []
