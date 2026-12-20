"""GeminiModel over a fake HTTP opener (no real calls), provider switch, fallback (D111)."""

import base64
import io
import json
import urllib.error

import boto3
import pytest

from annasetu.adapters import wiring
from annasetu.adapters.intake_ai import FixtureFallback, GeminiError, GeminiModel
from annasetu.adapters.spend_guard import GuardedModel


class FakeOpener:
    def __init__(self, *replies):
        self.replies, self.requests = list(replies), []

    def __call__(self, req, timeout):
        self.requests.append((req, timeout))
        r = self.replies.pop(0)
        if isinstance(r, Exception):
            raise r
        return io.BytesIO(json.dumps(r).encode())


def answer(text):
    return {"candidates": [{"content": {"parts": [{"text": text}]}}]}


def test_complete_sends_json_request_with_photo_and_key_in_header(media_bucket):
    boto3.client("s3").put_object(Bucket=media_bucket, Key="photos/L1/a.jpg", Body=b"img")
    opener = FakeOpener(answer('{"language": "hi", "fields": {}}'))
    model = GeminiModel(lambda: "SECRET", boto3.client("s3"), bucket=media_bucket, opener=opener)
    out = model.complete("gemini-3.8-flash", "sys", "40 kilo dal", ["photos/L1/a.jpg"], 800)
    assert json.loads(out)["language"] == "hi"
    req, timeout = opener.requests[0]
    assert req.full_url.endswith("/models/gemini-3.8-flash:generateContent")
    assert "SECRET" not in req.full_url
    assert req.get_header("X-goog-api-key") == "SECRET"
    assert timeout == 20
    body = json.loads(req.data)
    assert body["systemInstruction"]["parts"][0]["text"] == "sys"
    parts = body["contents"][0]["parts"]
    assert parts[0] == {"text": "40 kilo dal"}
    assert parts[1]["inlineData"] == {
        "mimeType": "image/jpeg",
        "data": base64.b64encode(b"img").decode(),
    }
    assert body["generationConfig"]["responseMimeType"] == "application/json"
    assert body["generationConfig"]["maxOutputTokens"] == 800


def test_ask_is_plain_text():
    opener = FakeOpener(answer("Khana kitne baje bana?"))
    model = GeminiModel("K", None, bucket="b", opener=opener)
    assert model.ask("gemini-3.8-flash", "sys", "q", 120) == "Khana kitne baje bana?"
    assert "responseMimeType" not in json.loads(opener.requests[0][0].data)["generationConfig"]


@pytest.mark.parametrize(
    "reply",
    [
        urllib.error.HTTPError("u", 429, "quota", {}, None),
        urllib.error.URLError("down"),
        TimeoutError(),
        {"candidates": []},
        answer(""),
    ],
)
def test_errors_raise_gemini_error_without_the_key(reply):
    model = GeminiModel("SECRET", None, bucket="b", opener=FakeOpener(reply))
    with pytest.raises(GeminiError) as e:
        model.ask("m", "s", "t", 10)
    assert "SECRET" not in str(e.value)


def test_fixture_fallback_fills_from_keywords_when_model_errors():
    model = FixtureFallback(GeminiModel("K", None, bucket="b", opener=FakeOpener(TimeoutError())))
    out = json.loads(model.complete("m", "s", "40 kilo dal chawal, 8 baje bana, garam", [], 800))
    assert out["fields"]["quantity"]["value"] == {"amount": 40, "unit": "kilo"}


class Meter:
    def __init__(self):
        self.taken = []

    def take(self, meter, amount=1, user=None):
        self.taken.append(meter)


def test_gemini_calls_count_on_one_meter():
    meter = Meter()
    opener = FakeOpener(answer("{}"), answer("q"))
    guarded = GuardedModel(
        GeminiModel("K", None, bucket="b", opener=opener),
        meter,
        fallback_model="lite",
        main_meter="gemini",
        fallback_meter="gemini",
    )
    guarded.complete("lite", "s", "t", [], 10)
    guarded.ask("flash", "s", "t", 10)
    assert meter.taken == ["gemini", "gemini"]


def test_provider_switch(monkeypatch):
    wiring.intake_ai_config.cache_clear()
    wiring.intake_model.cache_clear()
    wiring.transcriber.cache_clear()
    monkeypatch.setenv("INTAKE_AI", "aws")
    monkeypatch.setenv("MEDIA_BUCKET", "b")
    try:
        cfg = wiring.intake_ai_config()
        assert cfg["provider"] == "gemini"
        assert cfg["mainModel"].startswith("gemini-")
        assert isinstance(wiring.intake_model(), FixtureFallback)
        assert type(wiring.transcriber()).__name__ == "FakeTranscriber"
    finally:
        wiring.intake_model.cache_clear()
        wiring.transcriber.cache_clear()


TRANSCRIPT = (
    "150 wedge plates rice Biryani Roti naan and paneer cook today at 7:30 p.m. Kept hot and"
    " covered and was on Buffet display pickup from sector 7 rohini Delhi From 9 30 PM until"
    " 11 30 PM"
)


def test_http_error_names_googles_reason_without_the_key():
    # Live bug 2026-12-20: a wrong key gave a bare "HTTP 400"; the reason makes it obvious.
    body = {
        "error": {
            "code": 400,
            "status": "INVALID_ARGUMENT",
            "message": "API key not valid.",
            "details": [{"reason": "API_KEY_INVALID"}],
        }
    }
    err = urllib.error.HTTPError("u", 400, "bad", {}, io.BytesIO(json.dumps(body).encode()))
    model = GeminiModel("SECRET", None, bucket="b", opener=FakeOpener(err))
    with pytest.raises(GeminiError) as e:
        model.complete("gemini-3.8-flash", "sys", TRANSCRIPT, [], 800)
    assert "400" in str(e.value) and "API_KEY_INVALID" in str(e.value)
    assert "API key not valid" in str(e.value)
    assert "SECRET" not in str(e.value)


def test_keyword_filler_still_fills_this_transcript_when_gemini_rejects():
    err = urllib.error.HTTPError("u", 400, "bad", {}, io.BytesIO(b"{}"))
    model = FixtureFallback(GeminiModel("K", None, bucket="b", opener=FakeOpener(err)))
    out = json.loads(model.complete("m", "s", TRANSCRIPT, [], 800))
    assert out["fields"]["quantity"]["value"]["amount"] == 150
