"""Credit guard (D110): count paid AWS calls per IST day; refuse past the cap.

Wrappers raise `SpendLimitReached` (or return the free fallback) so every existing
fallback path runs: Donor fills the form, question shown as text, straight-line travel.
"""

import logging
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime, timedelta
from typing import Any

from botocore.exceptions import ClientError

from annasetu.domain.spend import SpendLimitReached, SpendLimits

log = logging.getLogger(__name__)
KEEP_FOR = timedelta(days=3)


class DynamoSpendMeter:
    """One atomic counter item per meter per day in the core table (TTL cleans up)."""

    def __init__(
        self, client: Any, *, table: str, limits: SpendLimits, now: Callable[[], datetime]
    ):
        self._db, self._table, self._limits, self._now = client, table, limits, now

    def take(self, meter: str, units: int = 1, *, user: str | None = None) -> None:
        cap = self._limits.cap(meter, user=user)
        now = self._now()
        if units > cap:
            raise SpendLimitReached(meter, "user" if user else "daily")
        key = self._limits.key(meter, now, user=user)
        try:
            self._db.update_item(
                TableName=self._table,
                Key={"pk": {"S": key}, "sk": {"S": "COUNT"}},
                UpdateExpression="ADD #c :u SET #t = if_not_exists(#t, :ttl)",
                ConditionExpression="attribute_not_exists(#c) OR #c <= :room",
                ExpressionAttributeNames={"#c": "used", "#t": "ttl"},
                ExpressionAttributeValues={
                    ":u": {"N": str(units)},
                    ":room": {"N": str(cap - units)},
                    ":ttl": {"N": str(int((now + KEEP_FOR).timestamp()))},
                },
            )
        except ClientError as e:
            if e.response["Error"]["Code"] == "ConditionalCheckFailedException":
                log.warning(
                    "Spend cap reached", extra={"meter": meter, "cap": cap, "user": bool(user)}
                )
                raise SpendLimitReached(meter, "user" if user else "daily") from None
            raise


class MemorySpendMeter:
    """Same rules in memory (tests, local runs)."""

    def __init__(self, limits: SpendLimits, now: Callable[[], datetime]) -> None:
        self._limits, self._now, self.used = limits, now, {}

    def take(self, meter: str, units: int = 1, *, user: str | None = None) -> None:
        key = self._limits.key(meter, self._now(), user=user)
        if self.used.get(key, 0) + units > self._limits.cap(meter, user=user):
            raise SpendLimitReached(meter, "user" if user else "daily")
        self.used[key] = self.used.get(key, 0) + units


class GuardedModel:
    """AI model calls: Bedrock's fallback model id has its own (smaller) cap; Gemini
    counts every call on one `gemini` meter (D111)."""

    def __init__(
        self,
        inner: Any,
        meter: Any,
        *,
        fallback_model: str,
        main_meter: str = "bedrock_main",
        fallback_meter: str = "bedrock_fallback",
    ) -> None:
        self._inner, self._meter, self._fallback = inner, meter, fallback_model
        self._meters = (main_meter, fallback_meter)

    def _take(self, model_id: str) -> None:
        self._meter.take(self._meters[1] if model_id == self._fallback else self._meters[0])

    def complete(
        self, model_id: str, system: str, text: str, photo_keys: Sequence[str], max_tokens: int
    ) -> str:
        self._take(model_id)
        return self._inner.complete(model_id, system, text, photo_keys, max_tokens)

    def ask(self, model_id: str, system: str, text: str, max_tokens: int) -> str:
        self._take(model_id)
        return self._inner.ask(model_id, system, text, max_tokens)


class GuardedVoice:
    def __init__(self, inner: Any, meter: Any) -> None:
        self._inner, self._meter = inner, meter

    def speak(self, text: str, voice: Mapping[str, str]) -> bytes:
        self._meter.take("polly")
        return self._inner.speak(text, voice)


class GuardedTravel:
    """Routes v2: over the cap → the free straight-line estimate (marked estimated)."""

    def __init__(self, inner: Any, free: Any, meter: Any) -> None:
        self._inner, self._free, self._meter = inner, free, meter

    def legs(self, listing_id: str, origin: Any, sites: Mapping[str, Any], *, vehicle: str = "CAR"):
        try:
            if sites:
                self._meter.take("routes_matrix", len(sites))
        except SpendLimitReached:
            return self._free.legs(listing_id, origin, sites, vehicle=vehicle)
        return self._inner.legs(listing_id, origin, sites, vehicle=vehicle)

    def route(self, origin: Any, dest: Any, *, vehicle: str = "CAR"):
        try:
            self._meter.take("routes")
        except SpendLimitReached:
            return None
        return self._inner.route(origin, dest, vehicle=vehicle)


class GuardedPlaces:
    """Address search: over the cap → no suggestions (Donor types the address)."""

    def __init__(self, inner: Any, meter: Any) -> None:
        self._inner, self._meter = inner, meter

    def _ok(self) -> bool:
        try:
            self._meter.take("places")
        except SpendLimitReached:
            return False
        return True

    def search(self, text: str, *, language: str = "en") -> list[dict[str, Any]]:
        return self._inner.search(text, language=language) if self._ok() else []

    def reverse(self, lat: float, lng: float, *, language: str = "en") -> list[dict[str, Any]]:
        return self._inner.reverse(lat, lng, language=language) if self._ok() else []
