"""Listing intake: merge each Turn into the draft, Plates, pickup window, confirm checks.

Pure rules (D30, D32, D86). AI extraction fills fields with a confidence; the
Donor can edit any field and AI never overwrites that edit. Follow-up
Questions for missing or vague key fields, then key fields the AI is unsure of
(under the confidence threshold), at most `maxRounds` (D100). Unsure fields
are also flagged so the review form highlights them.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any

from annasetu.config.loader import VersionedConfig
from annasetu.domain.onboarding import Field, caterer_errors, fssai_format_ok

AI, DONOR = "AI", "DONOR"


class _Vague:
    """Quantity in a unit the rules can't convert (handi, degh, tray, unknown)."""

    def __repr__(self) -> str:
        return "VAGUE"


VAGUE = _Vague()


@dataclass(frozen=True)
class IntakeRules:
    version: str
    grams_per_plate: int
    unit_kinds: Mapping[str, str]  # word → KG | GRAM | LITRE | PLATE
    vague_units: frozenset[str]
    key_fields: tuple[str, ...]
    max_rounds: int
    max_fields_per_question: int
    confidence_threshold: float
    max_recording_seconds: int
    min_photos: int
    max_photos: int
    draft_ttl_hours: int
    pickup_window_minutes: int

    @classmethod
    def from_config(cls, config: VersionedConfig) -> "IntakeRules":
        d = config.data
        kinds = {w.lower(): kind for kind, words in d["units"].items() for w in words}
        return cls(
            version=config.version,
            grams_per_plate=int(d["gramsPerPlate"]),
            unit_kinds=kinds,
            vague_units=frozenset(w.lower() for w in d["vagueUnits"]),
            key_fields=tuple(d["keyFields"]),
            max_rounds=int(d["maxRounds"]),
            max_fields_per_question=int(d["maxFieldsPerQuestion"]),
            confidence_threshold=float(d["confidenceThreshold"]),
            max_recording_seconds=int(d["maxRecordingSeconds"]),
            min_photos=int(d["minPhotos"]),
            max_photos=int(d["maxPhotos"]),
            draft_ttl_hours=int(d["draftTtlHours"]),
            pickup_window_minutes=int(d["pickupWindowMinutes"]),
        )


# --- Plates ---


def _unit(word: str | None) -> str:
    return (word or "").strip().lower().rstrip(".")


def to_plates(amount: Any, unit: str | None, rules: IntakeRules) -> int | _Vague:
    """kg and litres ÷ (grams per Plate / 1000), rounded down; Plates as given (D30, D86)."""
    if isinstance(amount, bool) or not isinstance(amount, int | float | Decimal | str):
        return VAGUE
    try:
        qty = Decimal(str(amount))
    except InvalidOperation:
        return VAGUE
    if not qty.is_finite() or qty <= 0:
        return VAGUE
    kind = rules.unit_kinds.get(_unit(unit))
    grams = {"KG": 1000, "LITRE": 1000, "GRAM": 1}.get(kind or "")
    if grams is not None:
        plates = int(qty * grams // rules.grams_per_plate)
    elif kind == "PLATE":
        plates = int(qty)
    else:
        return VAGUE  # vague (handi, degh, tray) or unknown unit: ask
    return plates if plates > 0 else VAGUE


# --- merge_turn ---


@dataclass(frozen=True)
class FieldValue:
    """A draft field: the value, who set it, and AI confidence (None for the Donor)."""

    value: Any
    source: str
    confidence: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return {"value": self.value, "source": self.source, "confidence": self.confidence}

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> "FieldValue":
        conf = raw.get("confidence")
        return cls(raw.get("value"), raw.get("source", AI), None if conf is None else float(conf))


@dataclass(frozen=True)
class Extracted:
    """One field from AI extraction of a Turn."""

    value: Any
    confidence: float


@dataclass(frozen=True)
class Ask:
    """Ask a Follow-up Question about `fields`; `vague` ones need "how many people?";
    `unsure` ones were heard but under the confidence threshold (confirm them)."""

    fields: tuple[str, ...]
    vague: tuple[str, ...] = ()
    unsure: tuple[str, ...] = ()


class _Review:
    def __repr__(self) -> str:
        return "REVIEW"


REVIEW = _Review()


@dataclass(frozen=True)
class TurnResult:
    fields: Mapping[str, FieldValue]
    round: int  # Follow-up rounds asked so far
    next_step: Ask | _Review
    gaps: tuple[str, ...] = ()  # key fields still missing or vague
    flagged: tuple[str, ...] = ()  # AI fields under the confidence threshold
    vague: tuple[str, ...] = field(default=())


def _empty(value: Any) -> bool:
    return value is None or value == "" or value == [] or value == {}


def merge_turn(
    draft: Mapping[str, FieldValue],
    round_no: int,
    extraction: Mapping[str, Extracted],
    rules: IntakeRules,
    *,
    skip: bool = False,
    confirmed: frozenset[str] = frozenset(),
) -> TurnResult:
    """`confirmed`: unsure fields already asked once; they stay flagged, not re-asked."""
    fields = dict(draft)
    for name, got in extraction.items():
        current = fields.get(name)
        if (current and current.source == DONOR) or _empty(got.value):
            continue  # never overwrite a Donor edit; never erase with an empty answer
        fields[name] = FieldValue(got.value, AI, got.confidence)
        if name == "quantity":
            _set_plates(fields, got, rules)

    gaps, vague = _gaps(fields, rules)
    flagged = tuple(
        n
        for n, f in fields.items()
        if f.source == AI
        and f.confidence is not None
        and f.confidence < rules.confidence_threshold
        and n not in gaps
    )
    unsure = tuple(n for n in flagged if n in rules.key_fields and n not in confirmed)
    wanted = gaps + unsure
    if skip or not wanted or round_no >= rules.max_rounds:
        return TurnResult(fields, round_no, REVIEW, gaps, flagged, vague)
    asked = wanted[: rules.max_fields_per_question]
    step = Ask(
        fields=asked,
        vague=tuple(g for g in asked if g in vague),
        unsure=tuple(g for g in asked if g in unsure),
    )
    return TurnResult(fields, round_no + 1, step, gaps, flagged, vague)


def _set_plates(fields: dict[str, FieldValue], got: Extracted, rules: IntakeRules) -> None:
    plates_field = fields.get("plates")
    if plates_field and plates_field.source == DONOR:
        return
    q = got.value if isinstance(got.value, Mapping) else {}
    plates = to_plates(q.get("amount"), q.get("unit"), rules)
    if plates is VAGUE:
        fields.pop("plates", None)
    else:
        fields["plates"] = FieldValue(plates, AI, got.confidence)


def _gaps(
    fields: Mapping[str, FieldValue], rules: IntakeRules
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    gaps, vague = [], []
    for name in rules.key_fields:
        if name == "quantity":
            if fields.get("plates") and not _empty(fields["plates"].value):
                continue  # Plates known (from a unit, or typed by the Donor)
            if "quantity" in fields:
                vague.append(name)
            gaps.append(name)
        elif name not in fields or _empty(fields[name].value):
            gaps.append(name)
    return tuple(gaps), tuple(vague)


# --- Pickup window ---


def default_pickup_window(
    now: datetime, safe_until: datetime | None, rules: IntakeRules
) -> tuple[datetime, datetime]:
    """Now … the earlier of now + 60 min and Safe-until (D86, criterion 16)."""
    end = now + timedelta(minutes=rules.pickup_window_minutes)
    if safe_until is not None:
        end = max(now, min(end, safe_until))
    return now, end


# --- Confirm checks ---


@dataclass(frozen=True)
class ConfirmDraft:
    photo_keys: Sequence[str]
    dishes: Sequence[Mapping[str, Any]]
    plates: int | None
    caterer_licence: Mapping[str, Any] | None  # {name, fssaiNumber}, per Listing (D86)


def validate_for_confirm(
    draft: ConfirmDraft,
    rules: IntakeRules,
    *,
    licence_rule: str,
    donor_fssai: str | None,
) -> list[Field]:
    """Problems that block confirm (`422 VALIDATION_FAILED`). Empty list = may confirm."""
    problems: list[Field] = []
    if len(draft.photo_keys) < rules.min_photos:
        problems.append(Field("photos", "PHOTO_REQUIRED"))
    elif len(draft.photo_keys) > rules.max_photos:
        problems.append(Field("photos", "TOO_MANY_PHOTOS"))
    if not draft.dishes:
        problems.append(Field("dishes", "DISH_REQUIRED"))
    for i, dish in enumerate(draft.dishes):
        if not str(dish.get("name") or "").strip():
            problems.append(Field(f"dishes[{i}].name", "REQUIRED"))
    plates = draft.plates
    if isinstance(plates, bool) or not isinstance(plates, int) or plates <= 0:
        problems.append(Field("plates", "PLATES_REQUIRED"))
    needs_caterer = licence_rule == "CATERER" or (
        licence_rule == "OWN_OR_CATERER" and not fssai_format_ok(donor_fssai)
    )
    if needs_caterer:
        if not draft.caterer_licence:
            problems.append(Field("catererLicence", "LICENSED_CATERER_REQUIRED"))
        else:
            problems += caterer_errors(draft.caterer_licence, "catererLicence")
    return problems
