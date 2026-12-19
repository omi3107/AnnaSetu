"""Impact rules (impact-dashboard spec, D46, D48, D53, D73, D92, D93; criteria 1–5)."""

from datetime import date, datetime, timedelta

import pytest

from annasetu.config.loader import load_config
from annasetu.domain.impact import (
    ImpactContext,
    ImpactRules,
    apply,
    area_of,
    deltas,
    estimated_kg,
    fold,
    hotspots,
    hunger_gap,
    journey,
    period_days,
    reason_key,
    tiles,
)
from annasetu.domain.intake import IntakeRules
from annasetu.domain.meal_service import IST

RULES = ImpactRules.from_config(
    load_config("impact_rules_v1"), IntakeRules.from_config(load_config("intake"))
)
AT = datetime(2026, 12, 19, 21, 0, tzinfo=IST)
DAY = "DAY#2026-12-19"


def ctx(**kw):
    base = {
        "at": AT,
        "donor_id": "d1",
        "pickup_area": "rohini",
        "site_id": "s1",
        "site_area": "karol-bagh",
        "org_id": "o1",
        "volunteer_id": "v1",
        "meal_service_id": "ms1",
        "meal_service_date": "2026-12-19",
        "listing_plates": 100,
        "original_quantity": None,
        "safe_until": AT + timedelta(hours=2),
        "delivered_at": AT,
    }
    return ImpactContext(**{**base, **kw})


def ev(type_, **data):
    return {"type": type_, "eventId": "e1", "data": data}


def city(stats, period=DAY):
    return stats.get(("CITY#delhi", period), {})


# --- apply / deltas ---


def test_handover_alone_never_counts():
    """Criterion 1: Handed Over but not confirmed → Meals Served unchanged."""
    assert deltas(ev("JobHandedOver", plates=40), ctx(), RULES) == {}


def test_confirmed_delivery_counts_actual_plates_in_every_scope():
    stats = apply({}, deltas(ev("JobDelivered", plates=40), ctx(), RULES))
    for scope in (
        "CITY#delhi",
        "AREA#karol-bagh",
        "SITE#s1",
        "DONOR#d1",
        "ORG#o1",
        "VOL#v1",
    ):
        for period in (DAY, "TOTAL"):
            row = stats[(scope, period)]
            assert row["mealsServed"] == 40
            assert row["platesDelivered"] == 40
            assert row["platesOutcomeNotRecorded"] == 40
    assert stats[("MEAL#s1#ms1", DAY)]["mealsServed"] == 40


def test_meal_scope_uses_the_meal_service_date():
    after_midnight = AT.replace(day=20, hour=0, minute=30)
    d = deltas(ev("JobDelivered", plates=5), ctx(at=after_midnight), RULES)
    assert ("MEAL#s1#ms1", "DAY#2026-12-19") in d
    assert ("CITY#delhi", "DAY#2026-12-20") in d


def test_within_safe_time_only_when_delivered_before_safe_until():
    ok = apply({}, deltas(ev("JobDelivered", plates=10), ctx(), RULES))
    late = apply({}, deltas(ev("JobDelivered", plates=10), ctx(safe_until=AT), RULES))
    assert city(ok)["deliveredWithinSafeTime"] == 10
    assert city(late).get("deliveredWithinSafeTime", 0) == 0


def test_listing_confirmed_counts_listed_plates_and_verdict():
    d = deltas(ev("ListingConfirmed", plates=100, verdict="CAUTION"), ctx(), RULES)
    stats = apply({}, d)
    assert city(stats)["platesListed"] == 100
    assert city(stats)["verdictCounts.caution"] == 1
    assert stats[("AREA#rohini", DAY)]["platesListed"] == 100
    assert stats[("DONOR#d1", "TOTAL")]["platesListed"] == 100


def test_site_outcome_moves_plates_from_not_recorded_on_the_delivery_day():
    """Criterion 3: only a recorded Site Outcome counts as Served."""
    stats = apply({}, deltas(ev("JobDelivered", plates=40), ctx(), RULES))
    assert city(stats).get("platesServed", 0) == 0
    later = ctx(at=AT + timedelta(hours=12))
    outcome = ev("SiteOutcomeRecorded", platesServed=30, platesDiscarded=10, reason="Spilled")
    stats = apply(stats, deltas(outcome, later, RULES))
    row = city(stats)
    assert (row["platesServed"], row["platesDiscarded"], row["platesOutcomeNotRecorded"]) == (
        30,
        10,
        0,
    )
    assert row["discardsByReason.spilled"] == 1


def test_discards_and_rejections_by_reason():
    job_discard = deltas(
        ev("JobDiscarded", plates=20, by="VOLUNTEER", reason="Smelled off"), ctx(), RULES
    )
    remainder = deltas(ev("RemainderDiscarded", plates=5, reason="NO_SITE"), ctx(), RULES)
    reject = deltas(
        ev("DecisionMade", step="PICKUP", decision="REJECT", verdict="SAFE", reason="Cold"),
        ctx(),
        RULES,
    )
    stats = apply(apply(apply({}, job_discard), remainder), reject)
    row = city(stats)
    assert row["platesDiscarded"] == 25
    assert row["discardsByReason.smelled off"] == 1
    assert row["discardsByReason.NO_SITE"] == 1
    assert row["rejectionsByReason.PICKUP:cold"] == 1


def test_unsafe_or_expired_accepted_is_counted():
    unsafe = ev("DecisionMade", step="DELIVERY", decision="ACCEPT", verdict="UNSAFE", expired=False)
    expired = ev("DecisionMade", step="PICKUP", decision="ACCEPT", verdict="SAFE", expired=True)
    safe = ev("DecisionMade", step="PICKUP", decision="ACCEPT", verdict="SAFE", expired=False)
    stats = {}
    for e in (unsafe, expired, safe):
        stats = apply(stats, deltas(e, ctx(), RULES))
    assert city(stats)["unsafeAccepted"] == 2


def test_unknown_area_still_counts_in_the_city():
    stats = apply({}, deltas(ev("JobDelivered", plates=3), ctx(site_area=None), RULES))
    assert city(stats)["mealsServed"] == 3
    assert not any(scope.startswith("AREA#") for scope, _ in stats)


def test_fold_nests_map_fields():
    assert fold({"mealsServed": 2, "verdictCounts.safe": 1, "verdictCounts.unsafe": 0}) == {
        "mealsServed": 2,
        "verdictCounts": {"safe": 1, "unsafe": 0},
    }


def test_reason_key_keeps_codes_and_normalises_text():
    assert reason_key("NO_SITE") == "NO_SITE"
    assert reason_key("  Too   COLD ") == "too cold"
    assert reason_key(None) == "UNSPECIFIED"
    assert len(reason_key("x" * 200)) == 40


# --- estimated kg (criterion 2) ---


def test_estimated_kg_share_of_stated_kg():
    assert estimated_kg(40, 100, {"value": 40, "unit": "kg"}, RULES) == 16


def test_estimated_kg_litres_count_as_kg():
    assert estimated_kg(10, 20, {"value": 8, "unit": "litres"}, RULES) == 4


def test_estimated_kg_without_weight_uses_grams_per_plate():
    assert estimated_kg(40, 100, None, RULES) == 16
    assert estimated_kg(40, 100, {"value": 2, "unit": "handi"}, RULES) == 16


def test_delivery_adds_estimated_kg():
    q = {"value": 40, "unit": "kg"}
    stats = apply({}, deltas(ev("JobDelivered", plates=40), ctx(original_quantity=q), RULES))
    assert city(stats)["estimatedKg"] == 16


# --- tiles, periods, areas ---


def test_tiles_percent_within_safe_time():
    t = tiles(
        {"mealsServed": 40, "estimatedKg": 16, "platesDelivered": 40, "deliveredWithinSafeTime": 30}
    )
    assert t == {"mealsServed": 40, "estimatedKg": 16, "pctWithinSafeTime": 75}
    assert tiles({})["pctWithinSafeTime"] is None


@pytest.mark.parametrize(
    ("period", "today", "start", "end"),
    [
        ("TODAY", date(2026, 12, 19), date(2026, 12, 19), date(2026, 12, 19)),
        ("WEEK", date(2026, 12, 19), date(2026, 12, 13), date(2026, 12, 19)),
        ("WINTER", date(2026, 12, 19), date(2026, 11, 1), date(2026, 12, 19)),
        ("WINTER", date(2027, 1, 10), date(2026, 11, 1), date(2027, 1, 10)),
        ("WINTER", date(2027, 6, 1), date(2026, 11, 1), date(2027, 2, 28)),
    ],
)
def test_period_days(period, today, start, end):
    assert period_days(period, today, RULES) == (start, end)


def test_unknown_period_rejected():
    with pytest.raises(ValueError):
        period_days("YEAR", date(2026, 12, 19), RULES)


def test_area_of_matches_alias_in_free_text():
    assert area_of("Regharpura, Karol Bagh", RULES).id == "karol-bagh"
    assert area_of("Rohini Sector 26", RULES).id == "rohini"
    assert area_of("Kabir Basti, Subzi Mandi", RULES).id == "subzi-mandi"
    assert area_of("Somewhere else", RULES) is None
    assert area_of(None, RULES) is None


# --- hunger gap ---


def test_hunger_gap_percent_fed_per_area_and_meal_service():
    rows = [
        {"area": "dwarka", "mealService": "Dinner", "headcount": 60, "platesReceived": 30},
        {"area": "dwarka", "mealService": "Dinner", "headcount": 40, "platesReceived": 20},
        {"area": "rohini", "mealService": "Dinner", "headcount": 50, "platesReceived": 80},
        {"area": None, "mealService": "Dinner", "headcount": 10, "platesReceived": 0},
    ]
    out = hunger_gap(rows, RULES)
    assert [(r["areaId"], r["headcount"], r["fed"], r["pctFed"]) for r in out] == [
        ("dwarka", 100, 50, 50),
        ("rohini", 50, 50, 100),
    ]
    assert out[0]["areaName"] == {"en": "Dwarka", "hi": "द्वारका"}


def test_hunger_gap_skips_zero_headcount():
    assert (
        hunger_gap(
            [{"area": "dwarka", "mealService": "Lunch", "headcount": 0, "platesReceived": 5}], RULES
        )
        == []
    )


# --- hotspots (criterion 4) ---


def test_hotspots_are_area_level_and_stable():
    spots = hotspots({"dwarka": 12, "nowhere": 4, "rohini": 0}, RULES)
    assert [s["areaId"] for s in spots] == ["dwarka"]
    s = spots[0]
    assert set(s) == {"areaId", "areaName", "lat", "lng", "radiusMeters", "mealsServed"}
    assert abs(s["lat"] - 28.5921) < 0.004 and abs(s["lng"] - 77.046) < 0.004
    assert hotspots({"dwarka": 12}, RULES) == spots


# --- journey (criterion 5) ---

LISTING = {
    "listingId": "L1",
    "donorType": "CATERER",
    "cookedAt": "2026-12-19T12:00:00Z",
    "confirmedAt": "2026-12-19T13:00:00Z",
    "photoKeys": ["photos/L1/a.jpg", "photos/L1/b.jpg"],
    "pickupAddress": {"text": "Sector 7, Rohini", "lat": 28.7, "lng": 77.1, "area": "Rohini"},
    "businessName": "Sharma Caterers",
}
JOB = {
    "jobId": "J1",
    "state": "DELIVERED",
    "plates": 40,
    "platesDelivered": 40,
    "assignedAt": "2026-12-19T13:10:00Z",
    "pickedUpAt": "2026-12-19T13:40:00Z",
    "handoverPhotoKey": "handover/J1.jpg",
    "splitProofKey": "split/J1.jpg",
    "deliveredAt": "2026-12-19T14:20:00Z",
    "siteOutcome": "SERVED",
    "outcomeAt": "2026-12-19T15:00:00Z",
    "volunteerName": "Ravi",
}
SITE = {
    "siteId": "s1",
    "name": "Karol Bagh Site",
    "area": "Regharpura, Karol Bagh",
    "location": {"lat": 28.65, "lng": 77.19},
}


def test_journey_is_public_safe():
    j = journey(LISTING, JOB, SITE, RULES)
    assert j["photoKey"] == "photos/L1/a.jpg"
    assert j["donorType"] == "CATERER"
    assert j["pickupArea"]["id"] == "rohini" and j["siteArea"]["id"] == "karol-bagh"
    assert [s["step"] for s in j["steps"]] == [
        "COOKED",
        "LISTED",
        "ACCEPTED",
        "PICKED_UP",
        "DELIVERED",
        "SERVED",
    ]
    assert j["timeToPlateMinutes"] == 140
    assert j["route"] == [[77.0822, 28.7383], [77.1909, 28.6519]]
    text = repr(j)
    for secret in (
        "handover",
        "split",
        "Sharma",
        "Sector 7",
        "Ravi",
        "Karol Bagh Site",
        "28.65,",
        "77.19,",
    ):
        assert secret not in text


def test_journey_needs_a_confirmed_delivery_and_known_areas():
    assert journey(LISTING, {**JOB, "state": "HANDED_OVER"}, SITE, RULES) is None
    assert journey(LISTING, JOB, {**SITE, "area": "Unknown"}, RULES) is None


def test_journey_without_outcome_or_cooked_time_skips_those_steps():
    job = {k: v for k, v in JOB.items() if k not in ("siteOutcome", "outcomeAt")}
    listing = {**LISTING, "cookedAt": None}
    j = journey(listing, job, SITE, RULES)
    assert [s["step"] for s in j["steps"]] == ["LISTED", "ACCEPTED", "PICKED_UP", "DELIVERED"]
    assert j["timeToPlateMinutes"] is None


def test_journey_discarded_outcome_is_not_served():
    j = journey(LISTING, {**JOB, "siteOutcome": "DISCARDED"}, SITE, RULES)
    assert "SERVED" not in [s["step"] for s in j["steps"]]


def test_headcount_zero_is_real_and_missing_uses_need_factor():
    from annasetu.services.impact import _headcount

    site = {"capacity": 100}
    assert _headcount({"headcount": 0}, site, RULES) == 0
    assert _headcount({}, site, RULES) == round(100 * RULES.need_factor)


def test_trim_route_cuts_both_ends_so_addresses_stay_hidden():
    from annasetu.domain.impact import _metres, trim_route

    # ~1.1 km straight north line, points every ~111 m
    line = [[77.2, 28.6 + i * 0.001] for i in range(11)]
    out = trim_route(line, 300)
    assert out is not None
    assert _metres(line[0], out[0]) == pytest.approx(300, abs=2)
    assert _metres(line[-1], out[-1]) == pytest.approx(300, abs=2)
    assert all(28.6026 < p[1] < 28.6074 for p in out)


def test_trim_route_too_short_is_none():
    from annasetu.domain.impact import trim_route

    assert trim_route([[77.2, 28.6], [77.2, 28.604]], 300) is None
    assert trim_route([], 300) is None
