"""FSSAI Label fields (Surplus Food Regs 6(3), D7, D85)."""

from datetime import UTC, datetime

from annasetu.config.loader import load_config
from annasetu.domain.label import LabelDish, build_fssai_label
from annasetu.domain.safety import Dish, SafetyRules, assess

NOW = datetime(2026, 12, 19, 15, 0, tzinfo=UTC)
RULES = SafetyRules.from_data("safety_rules_v1", load_config("safety_rules_v1").data)
DISHES = [
    LabelDish("Dal makhani", "VEG", ("milk",)),
    LabelDish("Chicken curry", "NON_VEG", ()),
]


def assessment(cooked_at):
    return assess(
        [Dish("Dal makhani", ("DAL",)), Dish("Chicken curry", ("GRAVY",))],
        holding_state="HOT",
        cooked_at=cooked_at,
        on_display=False,
        now=NOW,
        rules=RULES,
    )


def test_label_has_every_field():
    label = build_fssai_label(
        "01JLISTING0000000000ABCDEF", DISHES, assessment(datetime(2026, 12, 19, 14, tzinfo=UTC))
    )
    assert label == {
        "listingRef": "ABCDEF",
        "foods": [
            {"name": "Dal makhani", "diet": "VEG", "allergens": ["milk"]},
            {"name": "Chicken curry", "diet": "NON_VEG", "allergens": []},
        ],
        "preparedAt": "2026-12-19T14:00:00.000Z",
        "preparedAtAssumed": False,
        "lastConsumptionAt": "2026-12-19T18:00:00.000Z",
        "rulesVersion": "safety_rules_v1",
        "updatedAfterPickup": False,
    }


def test_unknown_cooked_time_is_marked_assumed():
    label = build_fssai_label("L1", DISHES, assessment(None))
    assert label["preparedAtAssumed"] is True
    assert label["preparedAt"] == "2026-12-19T13:00:00.000Z"


def test_updated_after_pickup_flag():
    a = assessment(None)
    assert build_fssai_label("L1", DISHES, a, updated_after_pickup=True)["updatedAfterPickup"]
