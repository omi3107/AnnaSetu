"""Speak-to-List Turns: typed or spoken words → AI fills the draft → Follow-up or review.

REST saves a Turn and returns 202 (speak-to-list 03–05). A worker then extracts
fields with Bedrock (one fallback retry, D63), merges them with `merge_turn` (hand
edits never overwritten, D86), asks a Follow-up Question with Polly audio, or
opens the review form. Results are pushed (`listing.extracted`, `listing.followUp`,
`listing.voiceError`) and kept in `intake` for polling.
"""

import logging
import time
from collections.abc import Callable, Mapping
from datetime import datetime, timedelta
from typing import Any

from annasetu.adapters.listing_store import ListingRecord, ListingStore
from annasetu.domain.audit import Actor
from annasetu.domain.events import DomainEvent
from annasetu.domain.extraction import (
    Parsed,
    clean_question,
    cooked_at,
    needs_fallback,
    parse_extraction,
    pickup_until,
    question_request,
    question_text,
)
from annasetu.domain.ids import new_ulid
from annasetu.domain.intake import AI, DONOR, REVIEW, Extracted, FieldValue, IntakeRules, merge_turn
from annasetu.domain.onboarding import Field
from annasetu.domain.permissions import Membership
from annasetu.domain.roles import format_active_role
from annasetu.domain.safety import SafetyRules
from annasetu.domain.spend import SpendLimitReached
from annasetu.domain.timefmt import iso_utc
from annasetu.services import listings
from annasetu.services.errors import ServiceError, validation_failed

log = logging.getLogger(__name__)

TEXT_MAX = 1000
STUCK_AFTER = timedelta(minutes=3)  # a Turn still PROCESSING after this may be retried
AUDIO_TYPES = {"audio/webm": "webm", "audio/ogg": "ogg", "audio/mp4": "m4a", "audio/mpeg": "mp3"}
MAX_AUDIO_BYTES = 10 * 1024 * 1024
Notify = Callable[[str, str, Mapping[str, Any]], None]  # (type, listing_id, data)


def _intake(record: ListingRecord) -> dict[str, Any]:
    return dict(record.meta.get("intake") or {"status": "CAPTURING", "round": 0, "turns": []})


def _own(accounts, store, listing_id, user_id, membership, now):
    record, donor, active = listings.own_draft(
        accounts,
        store,
        listing_id,
        user_id=user_id,
        membership=membership,
        action="LISTING_CREATE",
        now=now,
    )
    if record.meta.get("state") != "DRAFT":
        raise ServiceError(409, "INVALID_TRANSITION", "Only a draft takes voice Turns")
    return record, active


# --- REST: start a Turn, skip ---


def submit_turn(
    accounts,
    store: ListingStore,
    media,
    publisher,
    transcriber,
    *,
    user_id: str,
    membership: Membership,
    listing_id: str,
    body: Mapping[str, Any],
    now: datetime,
    ai_config: Mapping[str, Any],
    spend=None,
) -> dict[str, Any]:
    """Save a typed (`text`) or recorded (`audioKey`) Turn; extraction runs async (202).

    `spend` (D110): per-user daily Turn cap + daily Transcribe cap, checked before saving;
    over a cap → 429 and the Donor fills the form themselves.
    """
    record, active = _own(accounts, store, listing_id, user_id, membership, now)
    intake = _intake(record)
    started = intake.get("updatedAt")
    if (
        intake.get("status") == "PROCESSING"
        and started
        and (datetime.fromisoformat(started) > now - STUCK_AFTER)
    ):
        raise ServiceError(409, "TURN_IN_PROGRESS", "Wait for the last Turn to finish")

    text, audio_key = body.get("text"), body.get("audioKey")
    if (text is None) == (audio_key is None):
        raise validation_failed([Field("text", "REQUIRED")])
    if text is not None and (not isinstance(text, str) or not 0 < len(text.strip()) <= TEXT_MAX):
        raise validation_failed([Field("text", "OUT_OF_RANGE")])
    if audio_key is not None:
        if not isinstance(audio_key, str) or not audio_key.startswith(f"audio/{listing_id}/"):
            raise validation_failed([Field("audioKey", "NOT_YOURS")])
        if media.size(audio_key) is None:
            raise validation_failed([Field("audioKey", "UPLOAD_MISSING")])

    if spend is not None:
        try:
            spend.take("voice_turns", user=user_id)
            if audio_key is not None:
                spend.take("transcribe")
        except SpendLimitReached as e:
            raise ServiceError(
                429,
                "DAILY_LIMIT_REACHED",
                "Voice listing is paused for today; fill in the form yourself",
                {"meter": e.meter, "fallback": "FILL_IN_MYSELF"},
            ) from None

    turns = list(intake.get("turns") or [])
    index = len(turns)
    turn: dict[str, Any] = {"at": iso_utc(now)}
    if text is not None:
        turn["text"] = text.strip()
    else:
        turn["audioKey"] = audio_key
    turns.append(turn)
    intake.update(
        status="PROCESSING",
        stage="EXTRACTING" if text is not None else "TRANSCRIBING",
        turns=turns,
        updatedAt=iso_utc(now),
    )
    intake.pop("error", None)
    store.save_draft(record, set_fields={"intake": intake})

    if text is not None:
        actor = Actor(user_id=user_id, role=format_active_role(active))
        publisher.publish(
            [
                DomainEvent.create(
                    type="IntakeTurnSubmitted",
                    listing_id=listing_id,
                    entity_id=listing_id,
                    actor=actor,
                    data={"turn": index},
                    now=now,
                )
            ]
        )
    else:
        transcriber.start(
            job_name=f"{listing_id}-{index}-{new_ulid()}",
            media_key=audio_key,
            output_key=f"transcribe/{listing_id}/{index}.json",
            languages=list(ai_config["transcribeLanguages"]),
        )
    return {"listingId": listing_id, "intake": intake}


def skip(
    accounts,
    store: ListingStore,
    *,
    user_id: str,
    membership: Membership,
    listing_id: str,
    now: datetime,
) -> dict[str, Any]:
    """ "Skip": open the review form at once; gaps stay as worst-case assumptions (criterion 5)."""
    record, _ = _own(accounts, store, listing_id, user_id, membership, now)
    intake = _intake(record)
    intake.update(status="REVIEW", updatedAt=iso_utc(now))
    intake.pop("question", None)
    store.save_draft(record, set_fields={"intake": intake})
    return {"listingId": listing_id, "intake": intake}


def create_audio_upload(
    accounts, store, media, *, user_id, membership, body, now
) -> dict[str, Any]:
    """Presigned PUT for one recording (`audio/` expires after 30 days, D33)."""
    ext = AUDIO_TYPES.get((body.get("contentType") or "").split(";")[0])
    if ext is None:
        raise validation_failed([Field("contentType", "UNKNOWN_VALUE")])
    listing_id = body.get("listingId")
    if not isinstance(listing_id, str) or not listing_id:
        raise validation_failed([Field("listingId", "REQUIRED")])
    _own(accounts, store, listing_id, user_id, membership, now)
    key = f"audio/{listing_id}/{new_ulid()}.{ext}"
    content_type = body["contentType"].split(";")[0]
    return {
        "key": key,
        "url": media.presign_put(key, content_type),
        "contentType": content_type,
        "expiresAt": iso_utc(now + timedelta(seconds=300)),
    }


# --- Worker: extraction, merge, Follow-up ---


def _extract(
    model, text: str, photo_keys, ai: Mapping[str, Any], rules: SafetyRules, intake: IntakeRules
):
    diets = listings.DIETS
    system = ai["systemPrompt"].replace("{categories}", ", ".join(sorted(rules.categories)))
    best: Parsed | None = None
    for attempt, model_id in enumerate((ai["mainModel"], ai["fallbackModel"]), start=1):
        began = time.monotonic()
        try:
            raw = model.complete(model_id, system, text, list(photo_keys), int(ai["maxTokens"]))
            parsed = parse_extraction(
                raw, categories=rules.categories, holding_states=rules.limits_minutes, diets=diets
            )
        except Exception:
            log.exception("Model call failed", extra={"modelId": model_id})
            parsed = None
        log.info(
            "intake model call",
            extra={
                "modelId": model_id,
                "attempt": attempt,
                "schemaOk": parsed is not None,
                "confidence": {
                    k: f.confidence for k, f in (parsed.fields if parsed else {}).items()
                },
                "latencyMs": int((time.monotonic() - began) * 1000),
            },
        )
        if parsed is not None:
            best = parsed  # a later failed call never discards an earlier good answer
        if not needs_fallback(parsed, intake):
            break
    return best


def _draft_fields(record: ListingRecord) -> dict[str, FieldValue]:
    meta, conf = record.meta, (record.meta.get("intake") or {}).get("confidence") or {}
    sources = meta.get("fieldSources") or {}

    def fv(name: str, value: Any, *source_keys: str) -> None:
        if value is None:
            return
        source = DONOR if any(sources.get(k) == DONOR for k in source_keys) else AI
        c = conf.get(name)
        out[name] = FieldValue(value, source, None if c is None else float(c))

    out: dict[str, FieldValue] = {}
    dishes = [
        {k: d.get(k) for k in ("name", "foodCategories", "diet")}
        for d in sorted(record.dishes, key=lambda d: d["dishId"])
    ]
    fv("dishes", dishes or None, "dishes")
    q = meta.get("originalQuantity")
    fv("quantity", q and {"amount": q.get("value"), "unit": q.get("unit")}, "originalQuantity")
    fv("plates", listings.whole(meta.get("plates")), "plates")
    fv("cookedAt", meta.get("cookedAt"), "cookedAt", "cookedAtUnknown")
    fv("holdingState", meta.get("holdingState"), "holdingState")
    return out


def _conversation(intake: Mapping[str, Any]) -> str:
    lines = []
    for t in intake.get("turns") or []:
        if t.get("question"):
            lines.append(f"Question asked: {t['question']}")
        if t.get("transcript"):
            lines.append(f"Donor said: {t['transcript']}")
    return "\n".join(lines)


def process_turn(
    store: ListingStore,
    model,
    voice,
    media,
    notify: Notify,
    *,
    listing_id: str,
    turn: int,
    transcript: str | None,
    now: datetime,
    intake_rules: IntakeRules,
    safety_rules: SafetyRules,
    ai_config: Mapping[str, Any],
) -> None:
    """Run extraction for Turn `turn` and move the draft to ASKING, REVIEW or ERROR.

    Idempotent: a Turn already processed (redelivered event) is ignored.
    """
    record = store.load(listing_id)
    if record is None or record.meta.get("state") != "DRAFT":
        return
    intake = _intake(record)
    turns = [dict(t) for t in intake.get("turns") or []]
    if turn >= len(turns) or turns[turn].get("processed"):
        return
    skipped = intake.get("status") == "REVIEW"  # Donor tapped Skip while this Turn ran
    turns[turn]["transcript"] = transcript if transcript is not None else turns[turn].get("text")
    turns[turn]["processed"] = True
    intake.update(turns=turns, updatedAt=iso_utc(now))

    parsed = _extract(
        model,
        _conversation(intake),
        record.meta.get("photoKeys") or [],
        ai_config,
        safety_rules,
        intake_rules,
    )
    if parsed is None:
        if skipped:
            store.save_draft(record, set_fields={"intake": intake})
            return
        intake.update(status="ERROR", error={"stage": "EXTRACTING"})
        store.save_draft(record, set_fields={"intake": intake})
        notify("listing.voiceError", listing_id, {"stage": "EXTRACTING", "retry": "FILL_IN_MYSELF"})
        return

    extracted = dict(parsed.fields)
    if "cookedAt" in extracted:
        e = extracted["cookedAt"]
        extracted["cookedAt"] = Extracted(iso_utc(cooked_at(e.value, now)), e.confidence)
    if "pickupUntil" in extracted:
        e = extracted.pop("pickupUntil")
        window = {"start": iso_utc(now), "end": iso_utc(pickup_until(e.value, now))}
        extracted["pickupWindow"] = Extracted(window, e.confidence)
    confirmed = frozenset(intake.get("confirmed") or [])
    result = merge_turn(
        _draft_fields(record),
        int(intake.get("round") or 0),
        extracted,
        intake_rules,
        skip=skipped,
        confirmed=confirmed,
    )

    sets, removes, dishes = _project(record, result.fields, listing_id)
    intake.update(
        round=result.round,
        detectedLanguage=parsed.language,
        gaps=list(result.gaps),
        flagged=list(result.flagged),
        confidence={
            k: f.confidence for k, f in result.fields.items() if f.source == AI and f.confidence
        },
    )
    question = None
    if result.next_step is REVIEW:
        intake["status"] = "REVIEW"
        intake.pop("question", None)
    else:
        text = _write_question(
            model,
            result.next_step,
            parsed.language,
            _conversation(intake),
            result.fields,
            ai_config,
        )
        question = {"text": text, "round": result.round, "fields": list(result.next_step.fields)}
        try:
            audio = voice.speak(
                text, ai_config["voices"].get(parsed.language) or ai_config["voices"]["en"]
            )
            key = f"tts/{listing_id}/{result.round}.mp3"
            media.put(key, audio, "audio/mpeg")
            question.update(audioKey=key, audioUrl=media.presign_get(key))
        except Exception:
            log.exception("Polly failed; question shown as text only")
        intake.update(
            status="ASKING",
            question=question,
            confirmed=sorted(confirmed | set(result.next_step.unsure)),
        )
        turns.append({"at": iso_utc(now), "question": text})
        intake["turns"] = turns
    store.save_draft(record, set_fields={**sets, "intake": intake}, remove=removes, dishes=dishes)

    notify(
        "listing.extracted",
        listing_id,
        {
            "fields": {k: v.to_dict() for k, v in result.fields.items()},
            "transcript": turns[turn]["transcript"],
            "detectedLanguage": parsed.language,
            "flagged": list(result.flagged),
            "gaps": list(result.gaps),
        },
    )
    if question:
        notify(
            "listing.followUp",
            listing_id,
            {
                "questionText": question["text"],
                "audioUrl": question.get("audioUrl"),
                "round": question["round"],
            },
        )


def _write_question(model, ask, language, conversation, fields, ai) -> str:
    """AI writes the question from the conversation (D100); config wording if that fails."""
    heard = {f: fields[f].value for f in ask.unsure if f in fields}
    request = question_request(ask, language, conversation, heard)
    try:
        text = clean_question(
            model.ask(
                ai["questionModel"], ai["questionPrompt"], request, int(ai["questionMaxTokens"])
            )
        )
    except Exception:
        log.exception("Question model failed; using config wording")
        text = None
    log.info(
        "intake question", extra={"modelId": ai["questionModel"], "fromModel": text is not None}
    )
    return text or question_text(ask, language, ai["questions"])


def _project(record: ListingRecord, fields: Mapping[str, FieldValue], listing_id: str):
    """Write AI-filled fields onto the draft; Donor fields are left as they are."""
    sets: dict[str, Any] = {}
    removes: list[str] = []
    sources = dict(record.meta.get("fieldSources") or {})
    dishes = None
    for name, f in fields.items():
        if f.source != AI or sources.get(name) == DONOR:
            continue
        if name == "dishes":
            dishes = [listings.clean_dish(d, listing_id, set()) for d in f.value]
        elif name == "quantity":
            sets["originalQuantity"] = {"value": f.value["amount"], "unit": f.value["unit"]}
            sources["originalQuantity"] = AI
        else:
            sets[name] = f.value
        sources[name] = AI
    if "plates" not in fields and sources.get("plates") == AI and record.meta.get("plates"):
        removes.append("plates")  # quantity became vague: ask instead of keeping old Plates
    sets["fieldSources"] = sources
    return sets, removes, dishes


def transcription_done(
    store: ListingStore,
    media,
    model,
    voice,
    notify: Notify,
    *,
    job_name: str,
    status: str,
    now: datetime,
    intake_rules: IntakeRules,
    safety_rules: SafetyRules,
    ai_config: Mapping[str, Any],
) -> None:
    """Transcribe finished: read the transcript and run extraction (or report the error)."""
    try:
        listing_id, index, _ = job_name.split("-", 2)
        turn = int(index)
    except ValueError:
        log.warning("Not an intake transcription job", extra={"job": job_name})
        return
    record = store.load(listing_id)
    if record is None or record.meta.get("state") != "DRAFT":
        return
    if status != "COMPLETED":
        intake = _intake(record)
        intake.update(status="ERROR", error={"stage": "TRANSCRIBING"}, updatedAt=iso_utc(now))
        store.save_draft(record, set_fields={"intake": intake})
        notify("listing.voiceError", listing_id, {"stage": "TRANSCRIBING", "retry": "TRY_AGAIN"})
        return
    out = media.read_json(f"transcribe/{listing_id}/{turn}.json")
    transcript = " ".join(t["transcript"] for t in out["results"]["transcripts"]).strip()
    process_turn(
        store,
        model,
        voice,
        media,
        notify,
        listing_id=listing_id,
        turn=turn,
        transcript=transcript,
        now=now,
        intake_rules=intake_rules,
        safety_rules=safety_rules,
        ai_config=ai_config,
    )
