"""AI extraction output rules (speak-to-list 03, 04; D63, D86, D32)."""

import json
from datetime import UTC, datetime

from annasetu.config.loader import load_config
from annasetu.domain.extraction import (
    cooked_at,
    needs_fallback,
    parse_extraction,
    question_text,
)
from annasetu.domain.intake import Ask, IntakeRules

RULES = IntakeRules.from_config(load_config("intake"))
AI_CFG = load_config("intake_ai").data
KW = {
    "categories": {"DAL", "RICE", "GRAVY"},
    "holding_states": {"HOT", "ROOM_TEMP", "CHILLED"},
    "diets": {"VEG", "NON_VEG", "JAIN"},
}
GOOD = {
    "language": "hi",
    "fields": {
        "dishes": {
            "value": [
                {"name": "Dal", "foodCategories": ["DAL"], "diet": "VEG"},
                {"name": "Chawal", "foodCategories": ["RICE"], "diet": "VEG"},
            ],
            "confidence": 0.92,
        },
        "quantity": {"value": {"amount": 40, "unit": "kilo"}, "confidence": 0.95},
        "cookedAt": {"value": "20:00", "confidence": 0.9},
        "holdingState": {"value": "HOT", "confidence": 0.88},
    },
}


def test_parses_good_output_from_text():
    parsed = parse_extraction(json.dumps(GOOD), **KW)
    assert parsed.language == "hi"
    assert parsed.fields["quantity"].value == {"amount": 40, "unit": "kilo"}
    assert parsed.fields["cookedAt"].value == "20:00"
    assert [d["name"] for d in parsed.fields["dishes"].value] == ["Dal", "Chawal"]
    assert not needs_fallback(parsed, RULES)


def test_null_value_means_not_said():
    raw = {"language": "en", "fields": {"cookedAt": {"value": None, "confidence": 0}}}
    assert parse_extraction(raw, **KW).fields == {}


def bad(path_value):
    raw = json.loads(json.dumps(GOOD))
    field, value = path_value
    raw["fields"][field] = value
    return raw


def test_schema_failures_are_none_and_need_fallback():
    cases = [
        "not json",
        {"fields": GOOD["fields"]},  # no language
        {**GOOD, "language": "fr"},
        bad(("dishes", {"value": [{"name": "Dal", "foodCategories": ["SOUP"]}], "confidence": 1})),
        bad(("quantity", {"value": {"amount": -1, "unit": "kg"}, "confidence": 1})),
        bad(("cookedAt", {"value": "25:00", "confidence": 1})),
        bad(("holdingState", {"value": "WARM", "confidence": 1})),
        bad(("holdingState", {"value": "HOT", "confidence": 1.5})),
        bad(("colour", {"value": "red", "confidence": 1})),
    ]
    for raw in cases:
        assert parse_extraction(raw, **KW) is None, raw
        assert needs_fallback(None, RULES)


def test_key_field_under_threshold_needs_fallback():
    raw = bad(("cookedAt", {"value": "20:00", "confidence": 0.5}))
    assert needs_fallback(parse_extraction(raw, **KW), RULES)


def test_cooked_at_is_today_in_india_or_yesterday_if_later():
    now = datetime(2026, 12, 19, 16, 0, tzinfo=UTC)  # 21:30 IST
    assert cooked_at("20:00", now).astimezone(UTC) == datetime(2026, 12, 19, 14, 30, tzinfo=UTC)
    assert cooked_at("23:00", now).astimezone(UTC) == datetime(2026, 12, 18, 17, 30, tzinfo=UTC)


def test_question_in_language_with_vague_quantity_and_two_fields():
    q = AI_CFG["questions"]
    assert question_text(Ask(("cookedAt",)), "hi", q) == "खाना कितने बजे बना था?"
    ask = Ask(("quantity", "cookedAt"), vague=("quantity",))
    assert question_text(ask, "en", q) == (
        "About how many people can it feed? Also: What time was it cooked?"
    )
    assert question_text(Ask(("dishes",)), "ta", q) == "Which dishes are left?"


def test_question_request_says_what_to_ask_and_why():
    from annasetu.domain.extraction import question_request

    ask = Ask(("quantity", "cookedAt"), vague=("quantity",), unsure=("cookedAt",))
    msg = question_request(ask, "hi", "Donor said: 2 handi biryani", {"cookedAt": "20:00"})
    assert "Language: Hindi" in msg
    assert "2 handi biryani" in msg
    assert "how many people" in msg
    assert "confirm or correct: cookedAt (heard: '20:00')" in msg
    assert "Ask for" not in msg


def test_clean_question():
    from annasetu.domain.extraction import clean_question

    assert clean_question('  "Khana kitne baje bana?"\n') == "Khana kitne baje bana?"
    assert clean_question("") is None
    assert clean_question("x" * 201) is None
    assert clean_question(None) is None


def test_pickup_until_is_next_such_time_in_india():
    from annasetu.domain.extraction import pickup_until

    now = datetime(2026, 12, 19, 16, 0, tzinfo=UTC)  # 21:30 IST
    assert pickup_until("23:00", now).astimezone(UTC) == datetime(2026, 12, 19, 17, 30, tzinfo=UTC)
    assert pickup_until("09:00", now).astimezone(UTC) == datetime(2026, 12, 20, 3, 30, tzinfo=UTC)


def test_dish_allergens_and_pickup_until_parse():
    raw = json.loads(json.dumps(GOOD))
    raw["fields"]["dishes"]["value"][0]["allergens"] = ["nuts"]
    raw["fields"]["pickupUntil"] = {"value": "23:00", "confidence": 0.8}
    parsed = parse_extraction(raw, **KW)
    assert parsed.fields["dishes"].value[0]["allergens"] == ["nuts"]
    assert parsed.fields["pickupUntil"].value == "23:00"
    raw["fields"]["dishes"]["value"][0]["allergens"] = [3]
    assert parse_extraction(raw, **KW) is None
