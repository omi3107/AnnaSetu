"""Share planning, Reply Window, Share lifecycle, Listing state (criteria 1–4, 8, 16; D74, D75)."""

from dataclasses import replace
from datetime import date, datetime, time, timedelta

import pytest

from annasetu.config.loader import load_config
from annasetu.domain.matching import (
    FoodToMatch,
    HeadcountRecord,
    InvalidTransition,
    MatchDish,
    MatchRules,
    SiteSnapshot,
    TravelLeg,
    candidates,
    listing_state,
    plan_shares,
    reply_window,
    score,
    share_transition,
)
from annasetu.domain.meal_service import IST, MealService

RULES = MatchRules.from_config(load_config("match_rules_v1"))
NOW = datetime(2026, 12, 18, 17, 0, tzinfo=IST)
TONIGHT = date(2026, 12, 18)
DINNER = MealService("ms-dinner", "Dinner", time(19), time(1))
ALL_DIETS = frozenset({"VEG", "NON_VEG"})


def food(plates=300, dishes=None):
    return FoodToMatch(
        listing_id="L1",
        plates=plates,
        safe_until=datetime(2026, 12, 18, 23, 0, tzinfo=IST),
        needs_reheat=False,
        dishes=dishes or (MatchDish("rice", "VEG"), MatchDish("dal", "VEG")),
    )


def site(site_id, need, diets=ALL_DIETS, travel_min=20):
    return SiteSnapshot(
        site_id=site_id,
        org_id="O1",
        verified=True,
        active=True,
        diets=diets,
        can_reheat=True,
        capacity=500,
        meal_services=(DINNER,),
        headcounts={(TONIGHT, "ms-dinner"): HeadcountRecord(need, 0)},
    )


def ranked(f, sites, travel=None):
    travel = travel or {s.site_id: TravelLeg(4.0, 20) for s in sites}
    return score(candidates(f, sites, travel, NOW, RULES), RULES)


def plan(f, sites, plates=None, **kw):
    return plan_shares(f, ranked(f, sites), f.plates if plates is None else plates, RULES, **kw)


def sizes(p):
    return {s.site_id: s.plates for s in p.shares}


# --- plan_shares -----------------------------------------------------------------


def test_300_plates_across_needs_80_150_200():  # criterion 1
    f = food(300)
    p = plan(f, [site("A", 80), site("B", 150), site("C", 200)])
    assert len(p.shares) <= 3
    assert all(20 <= s.plates for s in p.shares)
    assert sum(sizes(p).values()) <= 300
    assert sizes(p) == {"C": 200, "B": 100}  # highest Need first, none above its Need
    assert p.remainder == 0


def test_at_most_three_shares_and_remainder_left_for_the_donor():
    f = food(400)
    p = plan(f, [site(x, 60) for x in "ABCDE"])
    assert len(p.shares) == 3
    assert p.remainder == 220
    assert p.remainder_action == "DONOR_DECIDES"


def test_listing_under_40_is_never_split():  # criterion 2
    f = food(35)
    p = plan(f, [site("A", 20), site("B", 25)])
    assert len(p.shares) == 1


def test_small_listing_goes_whole_to_a_site_with_enough_need():
    f = food(35)
    p = plan(f, [site("A", 200), site("B", 25)])
    assert sizes(p) == {"A": 35}


def test_sites_whose_need_is_under_the_minimum_share_are_skipped():
    f = food(100)
    p = plan(f, [site("A", 10), site("B", 200)])
    assert sizes(p) == {"B": 100}


def test_need_zero_gets_no_share():
    f = food(100)
    p = plan(f, [site("A", 0)])
    assert p.shares == ()
    assert (p.remainder, p.remainder_action) == (100, "DONOR_DECIDES")


def test_small_remainder_is_a_top_up():
    f = food(110)
    p = plan(f, [site("A", 95)])
    assert (sizes(p), p.remainder, p.remainder_action) == ({"A": 95}, 15, "TOP_UP")


def test_remainder_exactly_20_is_not_a_top_up():
    f = food(115)
    p = plan(f, [site("A", 95)])
    assert (p.remainder, p.remainder_action) == (20, "DONOR_DECIDES")


def test_nothing_left_means_no_remainder_action():
    f = food(50)
    assert plan(f, [site("A", 100)]).remainder_action is None


def test_plates_to_place_can_be_less_than_the_listing():
    f = food(300)
    assert sizes(plan(f, [site("A", 200)], plates=50)) == {"A": 50}


def test_veg_site_gets_no_chicken():  # criterion 3
    dishes = (MatchDish("dal", "VEG"), MatchDish("rice", "VEG"), MatchDish("chicken", "NON_VEG"))
    f = food(200, dishes)
    p = plan(f, [site("V", 150, diets=frozenset({"VEG"})), site("N", 100)])
    by_site = {s.site_id: {d.dish_id: d.ratio for d in s.dishes} for s in p.shares}
    assert "chicken" not in by_site["V"]
    assert by_site["N"]["chicken"] == 1.0
    assert by_site["V"]["rice"] == 0.75 and by_site["N"]["rice"] == 0.25


def test_indivisible_dish_goes_to_every_share_by_plate_ratio():  # criterion 4
    dishes = (MatchDish("rice", "VEG"), MatchDish("kheer", "VEG", indivisible=True))
    f = food(200, dishes)
    p = plan(f, [site("A", 150), site("B", 50)])
    kheer = {s.site_id: next(d for d in s.dishes if d.dish_id == "kheer") for s in p.shares}
    assert (kheer["A"].ratio, kheer["B"].ratio) == (0.75, 0.25)
    assert kheer["A"].indivisible


def test_remainder_keeps_its_part_of_each_dish():
    f = food(110)
    (s,) = plan(f, [site("A", 95)]).shares
    assert {d.dish_id: d.ratio for d in s.dishes} == {"rice": 0.8636, "dal": 0.8636}


def test_dish_fractions_scale_a_replan():
    f = food(100)
    (s,) = plan(f, [site("A", 200)], plates=50, dish_fractions={"rice": 0.5, "dal": 0.5}).shares
    assert {d.dish_id: d.ratio for d in s.dishes} == {"rice": 0.5, "dal": 0.5}


def test_share_carries_score_caution_and_meal_service():
    f = food(100)
    (s,) = plan(f, [site("A", 200)]).shares
    assert (s.meal_service_id, s.meal_service_date) == ("ms-dinner", TONIGHT)
    assert s.caution is False and s.score == 1.0
    assert s.match_reason["need"] == 200
    assert set(s.factors) == {"need", "margin", "travel", "volunteers", "fairness", "reliability"}


def test_same_input_same_plan():  # criterion 16
    f = food(300)
    sites = [site("A", 80), site("B", 150), site("C", 200)]
    assert plan(f, sites) == plan(f, list(reversed(sites)))


def test_top_up_flag():
    f = food(15)
    (s,) = plan(f, [site("A", 50)], is_top_up=True).shares
    assert s.is_top_up


# --- reply_window ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("minutes_left", "expected_seconds"),
    [
        (240, 600),  # capped at 10 min
        (40, 360),  # criterion 8: 15 % of 40 min = 6 min
        (10, 180),  # criterion 8: floor 3 min
        (0, 180),
        (-30, 180),  # already expired: still the floor
    ],
)
def test_reply_window(minutes_left, expected_seconds):
    window = reply_window(NOW, NOW + timedelta(minutes=minutes_left), RULES)
    assert window == timedelta(seconds=expected_seconds)


# --- Share lifecycle ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("state", "new"),
    [
        ("OFFERED", "ACCEPTED"),
        ("OFFERED", "REJECTED"),
        ("OFFERED", "TIMED_OUT"),
        ("OFFERED", "WITHDRAWN"),
        ("ACCEPTED", "COMPLETED"),
        ("ACCEPTED", "CANCELLED"),
    ],
)
def test_allowed_share_transitions(state, new):
    assert share_transition(state, new) == new


@pytest.mark.parametrize(
    ("state", "new"),
    [
        ("ACCEPTED", "REJECTED"),
        ("ACCEPTED", "WITHDRAWN"),
        ("REJECTED", "ACCEPTED"),
        ("TIMED_OUT", "ACCEPTED"),
        ("WITHDRAWN", "OFFERED"),
        ("COMPLETED", "CANCELLED"),
        ("CANCELLED", "ACCEPTED"),
        ("OFFERED", "COMPLETED"),
    ],
)
def test_invalid_share_transitions(state, new):
    with pytest.raises(InvalidTransition) as e:
        share_transition(state, new)
    assert e.value.code == "INVALID_TRANSITION"


# --- listing_state ----------------------------------------------------------------


def sh(state, offered, accepted=None):
    return {"state": state, "platesOffered": offered, "platesAccepted": accepted}


@pytest.mark.parametrize(
    ("shares", "jobs", "discarded", "expected"),
    [
        ([], [], 0, "OPEN"),
        ([sh("OFFERED", 200)], [], 0, "OPEN"),
        ([sh("REJECTED", 200)], [], 0, "OPEN"),
        ([sh("ACCEPTED", 200, 100), sh("OFFERED", 100)], [], 0, "PARTLY_MATCHED"),
        ([sh("ACCEPTED", 200, 200), sh("ACCEPTED", 100, 100)], [], 0, "MATCHED"),
        ([sh("ACCEPTED", 250, 250)], [], 50, "MATCHED"),
        ([sh("COMPLETED", 300, 300)], ["DELIVERED"], 0, "CLOSED"),
        ([sh("COMPLETED", 250, 250)], ["DELIVERED", "CANCELLED"], 50, "CLOSED"),
        ([sh("COMPLETED", 300, 300)], ["DELIVERED", "ASSIGNED"], 0, "MATCHED"),
        ([sh("REJECTED", 300)], [], 300, "CLOSED"),  # Donor discarded everything
        ([sh("CANCELLED", 300, 300)], ["CANCELLED"], 0, "OPEN"),  # cancelled → replan
    ],
)
def test_listing_state(shares, jobs, discarded, expected):
    assert listing_state(300, shares, jobs, discarded) == expected


def test_withdrawn_listing_stays_withdrawn():
    assert listing_state(300, [sh("WITHDRAWN", 300)], [], 0, withdrawn=True) == "WITHDRAWN"


def test_plan_with_replace_keeps_dataclass_semantics():
    f = food(100)
    p = plan(f, [site("A", 200)])
    assert replace(p, remainder=1).remainder == 1
