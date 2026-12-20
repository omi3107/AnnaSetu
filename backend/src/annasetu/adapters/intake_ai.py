"""AI, speech and voice for Speak-to-List: Bedrock, Polly, Transcribe, plus local fakes.

Real adapters run only when deployed (env names set by infra); locally and in tests
the fakes answer, so building costs no AWS credits.
"""

import base64
import json
import re
import urllib.error
import urllib.request
from collections.abc import Mapping, Sequence
from typing import Any

IMAGE_FORMATS = {"jpg": "jpeg", "jpeg": "jpeg", "png": "png", "webp": "webp"}


class BedrockModel:
    """One Converse call: system prompt + Donor's words + photos → model text."""

    def __init__(self, runtime: Any, s3: Any, *, bucket: str) -> None:
        self._runtime, self._s3, self._bucket = runtime, s3, bucket

    def complete(
        self, model_id: str, system: str, text: str, photo_keys: Sequence[str], max_tokens: int
    ) -> str:
        content: list[dict[str, Any]] = [{"text": text}]
        for key in photo_keys:
            fmt = IMAGE_FORMATS.get(key.rsplit(".", 1)[-1].lower())
            if fmt:
                body = self._s3.get_object(Bucket=self._bucket, Key=key)["Body"].read()
                content.append({"image": {"format": fmt, "source": {"bytes": body}}})
        res = self._runtime.converse(
            modelId=model_id,
            system=[{"text": system}],
            messages=[{"role": "user", "content": content}],
            inferenceConfig={"maxTokens": max_tokens, "temperature": 0},
        )
        parts = res["output"]["message"]["content"]
        return "".join(p.get("text", "") for p in parts)

    def ask(self, model_id: str, system: str, text: str, max_tokens: int) -> str:
        """Text-only call: writes one Follow-up Question."""
        return self.complete(model_id, system, text, [], max_tokens)


GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
IMAGE_MIME = {"jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp"}


class GeminiError(Exception):
    """Gemini call failed (HTTP error, timeout, blocked or empty answer). Never holds the key."""


def _gemini_reason(e: Any) -> str:
    """Google's error status, reason and message (never the key) so logs say why."""
    try:
        err = json.loads(e.read())["error"]
    except Exception:  # noqa: BLE001 - no readable body; the status code is enough
        return ""
    reasons = [d.get("reason") for d in err.get("details", []) if isinstance(d, dict)]
    bits = [err.get("status"), *[r for r in reasons if r], str(err.get("message", ""))[:200]]
    return ": " + " ".join(b for b in bits if b)


class GeminiModel:
    """Google Gemini `generateContent` over HTTPS with stdlib only (D111, demo provider).

    Same `complete` / `ask` interface as BedrockModel. The API key goes in the
    `x-goog-api-key` header, never in the URL or logs.
    """

    def __init__(
        self, api_key: Any, s3: Any, *, bucket: str, timeout_s: float = 20, opener: Any = None
    ) -> None:
        self._key = api_key  # str, or a callable returning it (read lazily from Secrets Manager)
        self._s3, self._bucket, self._timeout = s3, bucket, timeout_s
        self._open = opener or urllib.request.urlopen

    def _call(self, model_id: str, system: str, parts: list, max_tokens: int, as_json: bool) -> str:
        config: dict[str, Any] = {"maxOutputTokens": max_tokens, "temperature": 0}
        if as_json:
            config["responseMimeType"] = "application/json"
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": config,
        }
        key = self._key() if callable(self._key) else self._key
        req = urllib.request.Request(
            GEMINI_URL.format(model=model_id),
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json", "x-goog-api-key": key},
            method="POST",
        )
        try:
            with self._open(req, timeout=self._timeout) as res:
                out = json.loads(res.read())
        except urllib.error.HTTPError as e:
            reason = _gemini_reason(e).replace(key, "***") if key else _gemini_reason(e)
            raise GeminiError(f"Gemini HTTP {e.code} for {model_id}{reason}") from None
        except (urllib.error.URLError, TimeoutError, ValueError) as e:
            raise GeminiError(f"Gemini call failed for {model_id}: {type(e).__name__}") from None
        try:
            texts = [p.get("text", "") for p in out["candidates"][0]["content"]["parts"]]
        except (KeyError, IndexError, TypeError):
            raise GeminiError(f"Gemini returned no answer for {model_id}") from None
        text = "".join(texts).strip()
        if not text:
            raise GeminiError(f"Gemini returned empty text for {model_id}")
        return text

    def complete(
        self, model_id: str, system: str, text: str, photo_keys: Sequence[str], max_tokens: int
    ) -> str:
        parts: list[dict[str, Any]] = [{"text": text}]
        for key in photo_keys:
            fmt = IMAGE_FORMATS.get(key.rsplit(".", 1)[-1].lower())
            if fmt:
                data = self._s3.get_object(Bucket=self._bucket, Key=key)["Body"].read()
                parts.append(
                    {
                        "inlineData": {
                            "mimeType": IMAGE_MIME[fmt],
                            "data": base64.b64encode(data).decode(),
                        }
                    }
                )
        return self._call(model_id, system, parts, max_tokens, as_json=True)

    def ask(self, model_id: str, system: str, text: str, max_tokens: int) -> str:
        return self._call(model_id, system, [{"text": text}], max_tokens, as_json=False)


class FixtureFallback:
    """Last resort when the real model errors: the rule-based keyword filler (D111).

    Extraction still returns usable JSON; a failed question raises so the config
    wording is used. If the filler finds nothing, the Donor fills the form.
    """

    def __init__(self, inner: Any) -> None:
        self._inner = inner

    def complete(
        self, model_id: str, system: str, text: str, photo_keys: Sequence[str], max_tokens: int
    ) -> str:
        try:
            return self._inner.complete(model_id, system, text, photo_keys, max_tokens)
        except Exception as e:
            import logging

            logging.getLogger(__name__).warning("Model failed, using keyword filler: %s", e)
            return json.dumps(fixture_extraction(text))

    def ask(self, model_id: str, system: str, text: str, max_tokens: int) -> str:
        return self._inner.ask(model_id, system, text, max_tokens)


_DISHES = {
    "dal": ("Dal", "DAL"),
    "chawal": ("Rice", "RICE"),
    "rice": ("Rice", "RICE"),
    "biryani": ("Biryani", "RICE"),
    "roti": ("Roti", "ROTI_BREAD"),
    "paneer": ("Paneer curry", "GRAVY"),
    "kheer": ("Kheer", "MILK_SWEET"),
    "chicken": ("Chicken curry", "MEAT_FISH_EGG"),
}
_HOLDING = {"garam": "HOT", "hot": "HOT", "thanda": "ROOM_TEMP", "fridge": "CHILLED"}
_HINGLISH = ("baje", "hai", "bana", "garam", "kilo", "handi", "abhi", "log")


class FakeModel:
    """Keyword fixture standing in for Bedrock: same JSON shape, no AWS call.

    Tests can preset `replies` (one per call) to script schema failures.
    """

    def __init__(self, replies: Sequence[str] | None = None) -> None:
        self.replies = list(replies or [])
        self.question_replies: list[str] = []
        self.calls: list[str] = []

    def complete(
        self, model_id: str, system: str, text: str, photo_keys: Sequence[str], max_tokens: int
    ) -> str:
        self.calls.append(model_id)
        if self.replies:
            return self.replies.pop(0)
        return json.dumps(fixture_extraction(text))

    def ask(self, model_id: str, system: str, text: str, max_tokens: int) -> str:
        """Fixture question: names what it was told to ask (`Q: …`), or a preset reply."""
        self.calls.append(model_id)
        if self.question_replies:
            return self.question_replies.pop(0)
        wanted = [
            line for line in text.splitlines() if line.startswith(("Ask for", "Quantity", "Unsure"))
        ]
        return "Q: " + " | ".join(wanted)


def fixture_extraction(text: str) -> dict[str, Any]:
    words = text.lower()
    fields: dict[str, Any] = {}
    dishes = [v for k, v in _DISHES.items() if k in words]
    if dishes:
        diet = "NON_VEG" if any(c == "MEAT_FISH_EGG" for _, c in dishes) else "VEG"
        value = [{"name": n, "foodCategories": [c], "diet": diet} for n, c in dict(dishes).items()]
        fields["dishes"] = {"value": value, "confidence": 0.92}
    if m := re.search(r"(\d+(?:\.\d+)?)\s*([a-z]+)", words):
        if not m.group(2).startswith("baje"):
            amount = float(m.group(1))
            value = {"amount": int(amount) if amount.is_integer() else amount, "unit": m.group(2)}
            fields["quantity"] = {"value": value, "confidence": 0.95}
    if m := re.search(r"(\d{1,2})(?::(\d{2}))?\s*(baje|pm|am)", words):
        hour = int(m.group(1))
        if m.group(3) != "am" and hour < 12 and "subah" not in words:
            hour += 12
        fields["cookedAt"] = {"value": f"{hour:02d}:{m.group(2) or '00'}", "confidence": 0.9}
    for word, state in _HOLDING.items():
        if word in words:
            fields["holdingState"] = {"value": state, "confidence": 0.88}
            break
    if m := re.search(r"(?:pickup|le jao)\D{0,12}?(\d{1,2})(?::(\d{2}))?", words):
        hour = int(m.group(1))
        hour = hour + 12 if hour < 12 and "subah" not in words else hour
        fields["pickupUntil"] = {
            "value": f"{hour % 24:02d}:{m.group(2) or '00'}",
            "confidence": 0.85,
        }
    language = "hi" if any(w in words for w in _HINGLISH) else "en"
    return {"language": language, "fields": fields}


class PollyVoice:
    def __init__(self, polly: Any) -> None:
        self._polly = polly

    def speak(self, text: str, voice: Mapping[str, str]) -> bytes:
        res = self._polly.synthesize_speech(
            Text=text,
            OutputFormat="mp3",
            VoiceId=voice["voiceId"],
            LanguageCode=voice["languageCode"],
            Engine=voice["engine"],
        )
        return res["AudioStream"].read()


class FakeVoice:
    def __init__(self) -> None:
        self.spoken: list[str] = []

    def speak(self, text: str, voice: Mapping[str, str]) -> bytes:
        self.spoken.append(text)
        return b"ID3fake-mp3"


class TranscribeJobs:
    """Batch Transcribe, language identification limited to Hindi/English (D29)."""

    def __init__(self, transcribe: Any, *, bucket: str) -> None:
        self._transcribe, self._bucket = transcribe, bucket

    def start(self, job_name: str, media_key: str, output_key: str, languages: list[str]) -> None:
        self._transcribe.start_transcription_job(
            TranscriptionJobName=job_name,
            Media={"MediaFileUri": f"s3://{self._bucket}/{media_key}"},
            IdentifyLanguage=True,
            LanguageOptions=languages,
            OutputBucketName=self._bucket,
            OutputKey=output_key,
        )


class FakeTranscriber:
    def __init__(self) -> None:
        self.jobs: list[dict[str, Any]] = []

    def start(self, job_name: str, media_key: str, output_key: str, languages: list[str]) -> None:
        self.jobs.append(
            {"job": job_name, "media": media_key, "output": output_key, "languages": languages}
        )
