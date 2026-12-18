"""Listing intake rules (speak-to-list 01; D30, D32, D73, D86, D15, D70)."""

from datetime import UTC, datetime, timedelta

import pytest

from annasetu.config.loader import load_config
from annasetu.domain.intake import (
    REVIEW,
    VAGUE,
    Ask,
    ConfirmDraft,
    Extracted,
    FieldValue,
    IntakeRules,
    default_pickup_window,
    merge_turn,
    to_plates,
    validate_for_confirm,
)

RULES = IntakeRules.from_config(load_config("intake"))
NOW = datetime(2026, 12, 19, 15, 0, tzinfo=UTC)
CATERER = {"name": "Sharma Caterers", "fssaiNumber": "12345678901234"}


def ai(value, confidence=0.9):
    return Extracted(value, confidence)


FULL = {
    "dishes": ai([{"name": "dal"}, {"name": "rice"}]),
    "quantity": ai({"amount": 40, "unit": "kilo"}),
    "cookedAt": ai("2026-12-19T14:30:00Z"),
    "holdingState": ai("HOT"),
    "diet": ai("VEG"),
}


# --- config ---


def test_config_values():
    assert RULES.version == "intake_v2"
    assert (RULES.grams_per_plate, RULES.max_rounds, RULES.confidence_threshold) == (400, 5, 0.7)
    assert (RULES.max_recording_seconds, RULES.max_photos, RULES.draft_ttl_hours) == (120, 5, 24)
    assert RULES.key_fields == ("dishes", "quantity", "cookedAt", "holdingState")
    assert "handi" in RULES.vague_units and "हांडी" in RULES.vague_units


# --- to_plates ---


@pytest.mark.parametrize(
    ("amount", "unit", "plates"),
    [
        (40, "kg", 100),
        (40, "kilo", 100),
        (10, "किलो", 25),
        (1, "kg", 2),  # 2.5 rounded down
        (0.5, "kg", 1),
        (3, "litres", 7),
        (2.2, "L", 5),
        (5, "लीटर", 12),
        (800, "g", 2),
        (60, "plates", 60),
        (35, "log", 35),
        (12.7, "people", 12),
    ],
)
def test_to_plates(amount, unit, plates):
    assert to_plates(amount, unit, RULES) == plates


@pytest.mark.parametrize(
    ("amount", "unit"),
    [
        (2, "handi"),
        (1, "degh"),
        (3, "trays"),
        (2, "हांडी"),
        (4, "boxes"),
        (None, "kg"),
        (0, "kg"),
        (-1, "kg"),
        (2, None),
        ("many", "kg"),
        (True, "kg"),
    ],
)
def test_vague_or_unknown_units(amount, unit):
    assert to_plates(amount, unit, RULES) is VAGUE


# --- merge_turn ---


def test_complete_turn_goes_to_review_with_plates():
    result = merge_turn({}, 0, FULL, RULES)
    assert result.next_step == REVIEW
    assert result.round == 0
    assert result.fields["plates"] == FieldValue(100, "AI", 0.9)
    assert result.fields["holdingState"].value == "HOT"


def test_missing_cooked_time_is_asked():
    result = merge_turn({}, 0, {k: v for k, v in FULL.items() if k != "cookedAt"}, RULES)
    assert result.next_step == Ask(fields=("cookedAt",), vague=())
    assert result.round == 1


def test_vague_quantity_asks_how_many_people():
    turn = FULL | {"quantity": ai({"amount": 2, "unit": "handi"})}
    result = merge_turn({}, 0, turn, RULES)
    assert result.next_step == Ask(fields=("quantity",), vague=("quantity",))
    assert "plates" not in result.fields


def test_one_question_covers_at_most_two_fields():
    result = merge_turn({}, 0, {"dishes": FULL["dishes"]}, RULES)
    assert result.next_step == Ask(fields=("quantity", "cookedAt"), vague=())


def test_answer_fills_the_gap():
    first = merge_turn({}, 0, {k: v for k, v in FULL.items() if k != "cookedAt"}, RULES)
    second = merge_turn(first.fields, first.round, {"cookedAt": ai("2026-12-19T14:00:00Z")}, RULES)
    assert second.next_step == REVIEW
    assert second.fields["dishes"].value == [{"name": "dal"}, {"name": "rice"}]  # kept


def test_at_most_five_rounds_then_review_with_gaps():
    fields, rnd = {}, 0
    steps = []
    for _ in range(7):
        r = merge_turn(fields, rnd, {"dishes": FULL["dishes"]}, RULES)
        fields, rnd = r.fields, r.round
        steps.append(r.next_step)
    assert [s == REVIEW for s in steps] == [False] * 5 + [True, True]
    assert rnd == 5
    assert "cookedAt" in r.gaps


def test_skip_goes_to_review():
    result = merge_turn({}, 0, {}, RULES, skip=True)
    assert result.next_step == REVIEW
    assert set(result.gaps) == {"dishes", "quantity", "cookedAt", "holdingState"}


def test_unsure_key_field_is_flagged_and_asked_to_confirm():
    turn = FULL | {"cookedAt": ai("2026-12-19T14:30:00Z", 0.5)}
    result = merge_turn({}, 0, turn, RULES)
    assert result.next_step == Ask(("cookedAt",), unsure=("cookedAt",))
    assert result.flagged == ("cookedAt",)


def test_missing_fields_are_asked_before_unsure_ones():
    turn = {"dishes": ai([{"name": "dal"}], 0.5), "holdingState": ai("HOT")}
    result = merge_turn({}, 0, turn, RULES)
    assert result.next_step.fields == ("quantity", "cookedAt")


def test_unsure_non_key_field_is_only_flagged():
    turn = FULL | {"pickupWindow": ai({"end": "x"}, 0.4)}
    result = merge_turn({}, 0, turn, RULES)
    assert result.next_step == REVIEW
    assert result.flagged == ("pickupWindow",)


def test_donor_edits_are_never_overwritten_or_asked():
    donor = {
        "cookedAt": FieldValue("2026-12-19T13:00:00Z", "DONOR"),
        "plates": FieldValue(80, "DONOR"),
    }
    turn = FULL | {"cookedAt": ai("2026-12-19T14:30:00Z")}
    result = merge_turn(donor, 0, turn, RULES)
    assert result.fields["cookedAt"] == donor["cookedAt"]
    assert result.fields["plates"] == donor["plates"]  # 40 kg → 100 ignored
    # A vague quantity is not asked when the Donor set Plates by hand.
    vague = merge_turn(donor, 0, FULL | {"quantity": ai({"amount": 2, "unit": "handi"})}, RULES)
    assert vague.next_step == REVIEW


def test_empty_values_do_not_erase_earlier_answers():
    first = merge_turn({}, 0, FULL, RULES)
    again = merge_turn(
        first.fields, first.round, {"holdingState": ai(None), "dishes": ai([])}, RULES
    )
    assert again.fields["holdingState"].value == "HOT"
    assert again.fields["dishes"].value == [{"name": "dal"}, {"name": "rice"}]


# --- default_pickup_window (criterion 16) ---


def test_pickup_window_60_min():
    assert default_pickup_window(NOW, NOW + timedelta(hours=3), RULES) == (
        NOW,
        NOW + timedelta(minutes=60),
    )


def test_pickup_window_ends_at_safe_until():
    end = NOW + timedelta(minutes=25)
    assert default_pickup_window(NOW, end, RULES) == (NOW, end)


def test_pickup_window_never_negative_or_unknown():
    assert default_pickup_window(NOW, NOW - timedelta(minutes=5), RULES) == (NOW, NOW)
    assert default_pickup_window(NOW, None, RULES) == (NOW, NOW + timedelta(minutes=60))


# --- validate_for_confirm (criteria 9, 10) ---


def draft(**kw):
    base = dict(photo_keys=("p1",), dishes=({"name": "Dal"},), plates=100, caterer_licence=None)
    return ConfirmDraft(**(base | kw))


def problems(d, rule="OWN", own=None):
    return {
        (p.field, p.code)
        for p in validate_for_confirm(d, RULES, licence_rule=rule, donor_fssai=own)
    }


def test_valid_draft():
    assert problems(draft()) == set()


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ({"photo_keys": ()}, ("photos", "PHOTO_REQUIRED")),
        ({"photo_keys": tuple(f"p{i}" for i in range(6))}, ("photos", "TOO_MANY_PHOTOS")),
        ({"dishes": ()}, ("dishes", "DISH_REQUIRED")),
        ({"dishes": ({"name": " "},)}, ("dishes[0].name", "REQUIRED")),
        ({"plates": None}, ("plates", "PLATES_REQUIRED")),
        ({"plates": 0}, ("plates", "PLATES_REQUIRED")),
    ],
)
def test_blocking_problems(change, expected):
    assert expected in problems(draft(**change))


def test_function_organizer_needs_caterer_licence():
    assert problems(draft(), "CATERER") == {("catererLicence", "LICENSED_CATERER_REQUIRED")}
    bad = draft(caterer_licence={"name": "X", "fssaiNumber": "32345678901234"})
    assert problems(bad, "CATERER") == {("catererLicence.fssaiNumber", "FSSAI_FORMAT_INVALID")}
    assert problems(draft(caterer_licence=CATERER), "CATERER") == set()


def test_religious_place_without_own_number_needs_caterer():
    assert problems(draft(), "OWN_OR_CATERER", own="12345678901234") == set()
    assert problems(draft(), "OWN_OR_CATERER", own=None) == {
        ("catererLicence", "LICENSED_CATERER_REQUIRED")
    }
    assert problems(draft(caterer_licence=CATERER), "OWN_OR_CATERER") == set()


def test_confirmed_unsure_field_is_not_asked_again():
    turn = FULL | {"cookedAt": ai("2026-12-19T14:30:00Z", 0.5)}
    result = merge_turn({}, 1, turn, RULES, confirmed=frozenset({"cookedAt"}))
    assert result.next_step == REVIEW
    assert result.flagged == ("cookedAt",)
