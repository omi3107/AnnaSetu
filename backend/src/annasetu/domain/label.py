"""FSSAI Label fields for a Listing (Surplus Food Regs 6(3), Sch-I 2(1); D7).

Food names, date of preparation (or the assumed one), last date of consumption
(Safe-until), Diet and allergens per Dish, Listing ref. The source (Donor name
and area) is added when the label is read; the PWA renders dates in the
reader's language.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from annasetu.domain.safety import Assessment
from annasetu.domain.timefmt import iso_utc

REF_CHARS = 6


@dataclass(frozen=True)
class LabelDish:
    name: str
    diet: str | None
    allergens: tuple[str, ...] = ()


def build_fssai_label(
    listing_id: str,
    dishes: Sequence[LabelDish],
    assessment: Assessment,
    *,
    updated_after_pickup: bool = False,
) -> dict[str, Any]:
    return {
        "listingRef": listing_id[-REF_CHARS:],
        "foods": [
            {"name": d.name, "diet": d.diet, "allergens": list(d.allergens)} for d in dishes
        ],
        "preparedAt": iso_utc(assessment.cooked_at),
        "preparedAtAssumed": assessment.cooked_at_assumed,
        "lastConsumptionAt": iso_utc(assessment.safe_until),
        "rulesVersion": assessment.rules_version,
        "updatedAfterPickup": updated_after_pickup,
    }
