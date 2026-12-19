"""Speak-to-List Turns end to end (speak-to-list 03–05): REST 202 → worker → draft.

moto DynamoDB + S3; fake Bedrock, Polly, Transcribe and push (no AWS spend).
"""

import json
import logging
from datetime import UTC, datetime, timedelta, timezone

import boto3
import pytest
from test_listings_api import call, create, env, patch, upload_photo  # noqa: F401

from annasetu.adapters import wiring
from annasetu.adapters.intake_ai import FakeModel, FakeTranscriber, FakeVoice
from annasetu.handlers.events import intake_worker
from annasetu.handlers.rest import listings as listings_handler
from annasetu.handlers.rest import uploads as uploads_handler

CRITERION_1 = "40 kilo dal chawal, 8 baje bana, abhi garam hai"
# Today 21:00 IST: food cooked at "8 baje" (20:00) is still safe, whatever the wall-clock time.
_IST = timezone(timedelta(hours=5, minutes=30))
NOW = datetime.now(_IST).replace(hour=21, minute=0, second=0, microsecond=0).astimezone(UTC)


class Captured:
    def __init__(self):
        self.events, self.pushed = [], []

    def publish(self, events):
        self.events += [e.to_dict() for e in events]

    def notify(self, type_, listing_id, data):
        self.pushed.append((type_, data))


@pytest.fixture
def ai(env, monkeypatch):  # noqa: F811
    cap = Captured()
    fakes = {"model": FakeModel(), "voice": FakeVoice(), "transcriber": FakeTranscriber()}
    monkeypatch.setattr(wiring, "event_publisher", lambda: cap)
    monkeypatch.setattr(wiring, "listing_push", lambda: cap.notify)
    monkeypatch.setattr(wiring, "intake_model", lambda: fakes["model"])
    monkeypatch.setattr(wiring, "intake_voice", lambda: fakes["voice"])
    monkeypatch.setattr(wiring, "transcriber", lambda: fakes["transcriber"])
    monkeypatch.setattr(listings_handler, "utc_now", lambda: NOW)
    monkeypatch.setattr(intake_worker, "utc_now", lambda: NOW)
    cap.fakes = fakes
    return cap


def draft(api_event):
    _, listing = create(api_event)
    lid = listing["listingId"]
    photo = upload_photo(api_event, lid)
    patch(api_event, lid, {"photoKeys": [photo["key"]]})
    return lid


def turn(api_event, lid, body, **kw):
    return call(
        listings_handler,
        api_event,
        "POST",
        "/listings/{id}/voice-turns",
        body=body,
        path_params={"id": lid},
        **kw,
    )


def run_worker(ai):
    """Deliver every published IntakeTurnSubmitted to the worker, as EventBridge would."""
    while ai.events:
        e = ai.events.pop(0)
        intake_worker.handler({"detail-type": e["type"], "detail": e}, None)


def get(api_event, lid):
    status, out = call(
        listings_handler, api_event, "GET", "/listings/{id}", path_params={"id": lid}
    )
    assert status == 200, out
    return out["listing"]


def say(api_event, ai, lid, text):
    status, out = turn(api_event, lid, {"text": text})
    assert status == 202, out
    run_worker(ai)
    return get(api_event, lid)


def test_typed_turn_fills_the_form_without_follow_up(ai, api_event):
    lid = draft(api_event)
    status, out = turn(api_event, lid, {"text": CRITERION_1})
    assert status == 202
    assert out["intake"]["status"] == "PROCESSING"
    assert ai.events[0]["type"] == "IntakeTurnSubmitted"
    run_worker(ai)

    listing = get(api_event, lid)
    assert [d["name"] for d in listing["dishes"]] in (["Dal", "Rice"], ["Rice", "Dal"])
    assert {d["diet"] for d in listing["dishes"]} == {"VEG"}
    assert listing["plates"] == 100
    assert listing["originalQuantity"] == {"value": 40, "unit": "kilo"}
    assert listing["cookedAt"][11:16] == "14:30"  # 20:00 IST
    assert listing["holdingState"] == "HOT"
    assert listing["fieldSources"]["holdingState"] == "AI"
    intake = listing["intake"]
    assert intake["status"] == "REVIEW"
    assert intake["detectedLanguage"] == "hi"
    assert intake["turns"][0]["transcript"] == CRITERION_1
    assert [t for t, _ in ai.pushed] == ["listing.extracted"]
    assert ai.pushed[0][1]["fields"]["holdingState"]["confidence"] == pytest.approx(0.88)


def test_missing_cooked_time_asks_with_ai_question_and_audio(ai, api_event):
    lid = draft(api_event)
    listing = say(api_event, ai, lid, "40 kilo dal chawal, abhi garam hai")
    intake = listing["intake"]
    assert intake["status"] == "ASKING"
    assert intake["round"] == 1
    assert intake["question"]["text"] == "Q: Ask for (not said yet): cookedAt"
    assert ai.fakes["voice"].spoken == [intake["question"]["text"]]
    key = intake["question"]["audioKey"]
    assert boto3.client("s3").get_object(Bucket="media-test", Key=key)["Body"].read()
    assert key.startswith("tts/")  # expires after 30 days with audio/
    assert ai.pushed[-1][0] == "listing.followUp"
    assert ai.pushed[-1][1]["round"] == 1

    listing = say(api_event, ai, lid, "8 baje")
    assert listing["intake"]["status"] == "REVIEW"
    assert listing["holdingState"] == "HOT"  # earlier answer kept
    assert listing["cookedAt"][11:16] == "14:30"


def test_vague_unit_asks_how_many_people(ai, api_event):
    lid = draft(api_event)
    listing = say(api_event, ai, lid, "2 handi biryani, 8 baje bana, garam hai")
    assert "how many people" in listing["intake"]["question"]["text"]
    assert "plates" not in listing


def test_question_falls_back_to_config_wording_in_hindi(ai, api_event):
    ai.fakes["model"].question_replies = [""]
    lid = draft(api_event)
    listing = say(api_event, ai, lid, "40 kilo dal chawal, abhi garam hai")
    assert listing["intake"]["question"]["text"] == "खाना कितने बजे बना था?"


def test_unsure_field_is_asked_to_confirm(ai, api_event):
    from annasetu.adapters.intake_ai import fixture_extraction

    out = fixture_extraction(CRITERION_1)
    out["fields"]["cookedAt"]["confidence"] = 0.5
    ai.fakes["model"].replies = [json.dumps(out), json.dumps(out)]  # main + fallback both unsure
    lid = draft(api_event)
    listing = say(api_event, ai, lid, CRITERION_1)
    assert listing["intake"]["status"] == "ASKING"
    assert "Unsure, confirm or correct: cookedAt" in listing["intake"]["question"]["text"]
    assert listing["intake"]["flagged"] == ["cookedAt"]


def test_five_rounds_then_review_with_gaps(ai, api_event):
    lid = draft(api_event)
    for _ in range(5):
        listing = say(api_event, ai, lid, "pata nahi")
    assert listing["intake"]["status"] == "ASKING"
    listing = say(api_event, ai, lid, "pata nahi")
    assert listing["intake"]["status"] == "REVIEW"
    assert set(listing["intake"]["gaps"]) == {"dishes", "quantity", "cookedAt", "holdingState"}


def test_skip_opens_review_at_once(ai, api_event):
    lid = draft(api_event)
    say(api_event, ai, lid, "dal chawal")
    status, out = call(
        listings_handler,
        api_event,
        "POST",
        "/listings/{id}/voice-turns/skip",
        path_params={"id": lid},
    )
    assert status == 200
    assert out["intake"]["status"] == "REVIEW"
    assert "question" not in out["intake"]


def test_schema_failure_retries_on_fallback_then_reports_error(ai, api_event, caplog):
    ai.fakes["model"].replies = ["not json", "{}"]
    lid = draft(api_event)
    with caplog.at_level(logging.INFO, logger="annasetu.services.intake"):
        listing = say(api_event, ai, lid, CRITERION_1)
    cfg = wiring.intake_ai_config()
    assert ai.fakes["model"].calls == [cfg["mainModel"], cfg["fallbackModel"]]
    logged = [r.modelId for r in caplog.records if r.getMessage() == "intake model call"]
    assert logged == [cfg["mainModel"], cfg["fallbackModel"]]
    assert listing["intake"]["status"] == "ERROR"
    assert ai.pushed == [("listing.voiceError", {"stage": "EXTRACTING", "retry": "FILL_IN_MYSELF"})]


def test_fallback_answer_is_used(ai, api_event):
    from annasetu.adapters.intake_ai import fixture_extraction

    ai.fakes["model"].replies = ["oops", json.dumps(fixture_extraction(CRITERION_1))]
    lid = draft(api_event)
    assert say(api_event, ai, lid, CRITERION_1)["intake"]["status"] == "REVIEW"


def test_hand_edits_are_never_overwritten(ai, api_event):
    lid = draft(api_event)
    patch(api_event, lid, {"holdingState": "CHILLED", "plates": 30})
    listing = say(api_event, ai, lid, CRITERION_1)
    assert listing["holdingState"] == "CHILLED"
    assert listing["plates"] == 30
    assert listing["fieldSources"]["holdingState"] == "DONOR"


def test_redelivered_event_is_ignored(ai, api_event):
    lid = draft(api_event)
    turn(api_event, lid, {"text": CRITERION_1})
    event = ai.events[0]
    run_worker(ai)
    before = get(api_event, lid)["version"]
    intake_worker.handler({"detail-type": event["type"], "detail": event}, None)
    assert get(api_event, lid)["version"] == before


@pytest.mark.parametrize(
    ("body", "code"),
    [
        ({}, "REQUIRED"),
        ({"text": ""}, "OUT_OF_RANGE"),
        ({"audioKey": "audio/x/1.webm"}, "NOT_YOURS"),
    ],
)
def test_bad_turn_body_is_400(ai, api_event, body, code):
    lid = draft(api_event)
    status, out = turn(api_event, lid, body)
    assert status == 400
    assert out["error"]["details"]["fields"][0]["code"] == code


def test_second_turn_while_processing_is_409(ai, api_event):
    lid = draft(api_event)
    turn(api_event, lid, {"text": "dal"})
    status, out = turn(api_event, lid, {"text": "chawal"})
    assert (status, out["error"]["code"]) == (409, "TURN_IN_PROGRESS")


def test_other_donor_cannot_add_a_turn(ai, api_event):
    lid = draft(api_event)
    status, _ = turn(api_event, lid, {"text": "dal"}, sub="u2", role="DONOR:d2")
    assert status == 403


# --- Voice (speak-to-list 05) ---


def record(api_event, lid):
    status, up = call(
        uploads_handler,
        api_event,
        "POST",
        "/uploads",
        body={"kind": "AUDIO", "listingId": lid, "contentType": "audio/webm;codecs=opus"},
    )
    assert status == 201, up
    assert up["key"].startswith(f"audio/{lid}/")
    boto3.client("s3").put_object(Bucket="media-test", Key=up["key"], Body=b"webm")
    return up["key"]


def transcribe_event(job, status="COMPLETED"):
    return {
        "source": "aws.transcribe",
        "detail-type": "Transcribe Job State Change",
        "detail": {"TranscriptionJobName": job, "TranscriptionJobStatus": status},
    }


def test_voice_turn_is_transcribed_then_extracted(ai, api_event):
    lid = draft(api_event)
    key = record(api_event, lid)
    status, out = turn(api_event, lid, {"audioKey": key})
    assert status == 202
    assert out["intake"]["stage"] == "TRANSCRIBING"
    job = ai.fakes["transcriber"].jobs[0]
    assert job["languages"] == ["hi-IN", "en-IN"]
    assert job["output"].startswith("transcribe/")
    transcript = {"results": {"transcripts": [{"transcript": CRITERION_1}]}}
    boto3.client("s3").put_object(
        Bucket="media-test", Key=job["output"], Body=json.dumps(transcript).encode()
    )
    intake_worker.handler(transcribe_event(job["job"]), None)

    listing = get(api_event, lid)
    assert listing["plates"] == 100
    assert listing["intake"]["status"] == "REVIEW"
    assert listing["intake"]["turns"][0]["transcript"] == CRITERION_1
    assert ai.pushed[0][1]["transcript"] == CRITERION_1


def test_failed_transcription_reports_error(ai, api_event):
    lid = draft(api_event)
    turn(api_event, lid, {"audioKey": record(api_event, lid)})
    job = ai.fakes["transcriber"].jobs[0]["job"]
    intake_worker.handler(transcribe_event(job, "FAILED"), None)
    assert get(api_event, lid)["intake"]["error"] == {"stage": "TRANSCRIBING"}
    assert ai.pushed[0][0] == "listing.voiceError"


def test_audio_upload_rejects_other_types(ai, api_event):
    lid = draft(api_event)
    status, out = call(
        uploads_handler,
        api_event,
        "POST",
        "/uploads",
        body={"kind": "AUDIO", "listingId": lid, "contentType": "video/mp4"},
    )
    assert status == 400


def test_confirm_writes_transcripts_to_audit_log(ai, api_event, ddb, audit_table):
    lid = draft(api_event)
    say(api_event, ai, lid, CRITERION_1)
    patch(api_event, lid, {"servedOrDisplayed": False})
    status, out = call(
        listings_handler,
        api_event,
        "POST",
        "/listings/{id}/confirm",
        body={"decision": "ACCEPT"},
        path_params={"id": lid},
    )
    assert status == 200, out
    items = ddb.scan(TableName=audit_table)["Items"]
    recorded = [i for i in items if i["action"]["S"] == "TRANSCRIPT_RECORDED"]
    assert len(recorded) == 1
    assert CRITERION_1 in json.dumps(recorded[0])


def test_failed_fallback_keeps_the_first_good_answer(ai, api_event):
    from annasetu.adapters.intake_ai import fixture_extraction

    out = fixture_extraction(CRITERION_1)
    out["fields"]["cookedAt"]["confidence"] = 0.5
    ai.fakes["model"].replies = [json.dumps(out), "broken"]
    lid = draft(api_event)
    listing = say(api_event, ai, lid, CRITERION_1)
    assert listing["intake"]["status"] == "ASKING"  # not ERROR
    assert listing["plates"] == 100


def test_unsure_field_is_asked_once_then_only_flagged(ai, api_event):
    from annasetu.adapters.intake_ai import fixture_extraction

    out = fixture_extraction(CRITERION_1)
    out["fields"]["cookedAt"]["confidence"] = 0.5
    ai.fakes["model"].replies = [json.dumps(out)] * 4
    lid = draft(api_event)
    assert say(api_event, ai, lid, CRITERION_1)["intake"]["status"] == "ASKING"
    listing = say(api_event, ai, lid, "haan")
    assert listing["intake"]["status"] == "REVIEW"
    assert listing["intake"]["flagged"] == ["cookedAt"]


def test_skip_while_processing_wins_over_the_worker(ai, api_event):
    lid = draft(api_event)
    turn(api_event, lid, {"text": "dal"})
    call(
        listings_handler,
        api_event,
        "POST",
        "/listings/{id}/voice-turns/skip",
        path_params={"id": lid},
    )
    run_worker(ai)
    listing = get(api_event, lid)
    assert listing["intake"]["status"] == "REVIEW"
    assert listing["dishes"][0]["name"] == "Dal"  # fields still filled


def test_pickup_till_sets_the_window_end(ai, api_event):
    lid = draft(api_event)
    listing = say(api_event, ai, lid, CRITERION_1 + ", pickup till 11")
    assert listing["pickupWindow"]["end"][11:16] == "17:30"  # 23:00 IST


def test_daily_turn_cap_is_429_and_saves_nothing(ai, api_event, monkeypatch):
    """D110: past the per-user daily cap the Donor is told to fill the form themselves."""
    from annasetu.adapters import wiring

    lid = draft(api_event)
    monkeypatch.setattr(wiring.spend_meter(), "_limits", _limits(voice_turns=1))
    say(api_event, ai, lid, "dal")
    status, out = turn(api_event, lid, {"text": "chawal"})
    assert (status, out["error"]["code"]) == (429, "DAILY_LIMIT_REACHED")
    assert out["error"]["details"]["fallback"] == "FILL_IN_MYSELF"
    turns = get(api_event, lid)["intake"]["turns"]
    assert [x["text"] for x in turns if "text" in x] == ["dal"]


def _limits(**per_user):
    from annasetu.config.loader import VersionedConfig, load_config
    from annasetu.domain.spend import SpendLimits

    base = load_config("spend_limits_v1")
    data = {**base.data, "perUserDaily": per_user}
    return SpendLimits.from_config(VersionedConfig(base.name, base.version, data))
