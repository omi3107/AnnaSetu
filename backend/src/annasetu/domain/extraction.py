"""AI extraction output for a Turn: schema check, fallback rule, clock times, Follow-up text.

Pure (D5, D63, D86). The model only fills fields; this module decides whether its
JSON is usable. Bad JSON, or a key field under the confidence threshold, means one
retry on the fallback model.
"""

import json
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from annasetu.domain.intake import Ask, Extracted, IntakeRules

IST = timezone(timedelta(hours=5, minutes=30))
LANGUAGES = ("hi", "en")
NAME_MAX = 80


@dataclass(frozen=True)
class Parsed:
    fields: Mapping[str, Extracted]
    language: str


def _confidence(v: Any) -> float | None:
    if isinstance(v, bool) or not isinstance(v, int | float) or not 0 <= v <= 1:
        return None
    return float(v)


def _dishes(v: Any, categories: Collection[str], diets: Collection[str]) -> list | None:
    if not isinstance(v, list) or not v:
        return None
    out = []
    for d in v:
        if not isinstance(d, Mapping):
            return None
        name, cats, diet = d.get("name"), d.get("foodCategories") or [], d.get("diet")
        allergens = d.get("allergens") or []
        if not isinstance(allergens, list) or not all(
            isinstance(a, str) and 0 < len(a) <= 40 for a in allergens
        ):
            return None
        if not isinstance(name, str) or not name.strip() or len(name) > NAME_MAX:
            return None
        if not isinstance(cats, list) or any(c not in categories for c in cats):
            return None
        if diet is not None and diet not in diets:
            return None
        out.append(
            {
                "name": name.strip(),
                "foodCategories": list(cats),
                "diet": diet,
                "allergens": allergens,
            }
        )
    return out


def _quantity(v: Any) -> dict | None:
    if not isinstance(v, Mapping):
        return None
    amount, unit = v.get("amount"), v.get("unit")
    if isinstance(amount, bool) or not isinstance(amount, int | float) or amount <= 0:
        return None
    if not isinstance(unit, str) or not 0 < len(unit) <= 20:
        return None
    return {"amount": amount, "unit": unit}


def _clock(v: Any) -> str | None:
    try:
        hh, mm = (int(p) for p in str(v).split(":"))
    except ValueError:
        return None
    return f"{hh:02d}:{mm:02d}" if 0 <= hh < 24 and 0 <= mm < 60 else None


def parse_extraction(
    raw: str | Mapping[str, Any],
    *,
    categories: Collection[str],
    holding_states: Collection[str],
    diets: Collection[str],
) -> Parsed | None:
    """The model's JSON as fields, or None if any part breaks the schema.

    Shape: `{language, fields: {dishes|quantity|cookedAt|holdingState:
    {value, confidence}}}`; a missing or null value means "not said".
    """
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            return None
    if not isinstance(raw, Mapping) or raw.get("language") not in LANGUAGES:
        return None
    given = raw.get("fields")
    if not isinstance(given, Mapping):
        return None
    checks = {
        "dishes": lambda v: _dishes(v, categories, diets),
        "quantity": _quantity,
        "cookedAt": _clock,
        "holdingState": lambda v: v if v in holding_states else None,
        "pickupUntil": _clock,
    }
    fields: dict[str, Extracted] = {}
    for name, item in given.items():
        if name not in checks or not isinstance(item, Mapping):
            return None
        if item.get("value") is None:
            continue
        value, conf = checks[name](item["value"]), _confidence(item.get("confidence"))
        if value is None or conf is None:
            return None
        fields[name] = Extracted(value, conf)
    return Parsed(fields, raw["language"])


def needs_fallback(parsed: Parsed | None, rules: IntakeRules) -> bool:
    """Retry on the fallback model: schema failure or a key field under threshold (D63)."""
    if parsed is None:
        return True
    return any(
        f.confidence < rules.confidence_threshold
        for name, f in parsed.fields.items()
        if name in rules.key_fields
    )


def cooked_at(clock: str, now: datetime) -> datetime:
    """ "20:00" said in India → the latest such moment not after now (yesterday if later)."""
    local = now.astimezone(IST)
    hh, mm = (int(p) for p in clock.split(":"))
    at = local.replace(hour=hh, minute=mm, second=0, microsecond=0)
    if at > local + timedelta(minutes=5):
        at -= timedelta(days=1)
    return at


def pickup_until(clock: str, now: datetime) -> datetime:
    """ "pickup till 11" → the next such time in India after now (story 16)."""
    local = now.astimezone(IST)
    hh, mm = (int(p) for p in clock.split(":"))
    at = local.replace(hour=hh, minute=mm, second=0, microsecond=0)
    return at if at > local else at + timedelta(days=1)


def question_text(ask: Ask, language: str, templates: Mapping[str, Mapping[str, str]]) -> str:
    """One short Follow-up Question for the asked fields, in the Donor's language (D32)."""
    words = templates.get(language) or templates["en"]
    parts = [words["quantityVague" if f in ask.vague else f] for f in ask.fields]
    return words["join"].join(parts)


QUESTION_MAX = 200


def question_request(ask: Ask, language: str, conversation: str, heard: Mapping[str, Any]) -> str:
    """What the question-writing model is told: the talk so far and exactly what to ask.

    Missing fields are asked for; vague quantity asks how many people it feeds;
    unsure fields quote what was heard and ask the Donor to confirm or correct it.
    """
    lines = [
        f"Language: {'Hindi' if language == 'hi' else 'English'}",
        "Conversation:",
        conversation,
    ]
    missing = [f for f in ask.fields if f not in ask.vague and f not in ask.unsure]
    if missing:
        lines.append(f"Ask for (not said yet): {', '.join(missing)}")
    if ask.vague:
        lines.append("Quantity is in a vague unit: ask about how many people it can feed")
    for f in ask.unsure:
        lines.append(f"Unsure, confirm or correct: {f} (heard: {heard.get(f)!r})")
    return "\n".join(lines)


def clean_question(raw: Any) -> str | None:
    """The model's question as one short line, or None if unusable (then use a template)."""
    if not isinstance(raw, str):
        return None
    text = " ".join(raw.strip().strip('"“”').split())
    return text if 0 < len(text) <= QUESTION_MAX else None
