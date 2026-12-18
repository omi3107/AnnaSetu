"""Let event consumers ignore duplicates by event id (D84: at-least-once delivery).

A consumer claims `(consumer, eventId)` with a conditional put before doing its
work. A second delivery of the same event finds the claim and is skipped. If the
work fails, the claim is released so EventBridge's retry can run it again.
"""

import functools
import logging
import time
from collections.abc import Callable
from typing import Any

from botocore.exceptions import ClientError

log = logging.getLogger(__name__)

DEFAULT_TTL_S = 7 * 24 * 3600  # longer than EventBridge's retry window


class IdempotencyStore:
    """Claims kept in the `core` table: pk `EVT#<eventId>`, sk `CONSUMER#<name>`, TTL."""

    def __init__(
        self,
        dynamodb_client: Any,
        *,
        table: str,
        ttl_s: int = DEFAULT_TTL_S,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._db = dynamodb_client
        self._table = table
        self._ttl_s = ttl_s
        self._clock = clock

    @staticmethod
    def _key(consumer: str, event_id: str) -> dict[str, Any]:
        return {"pk": {"S": f"EVT#{event_id}"}, "sk": {"S": f"CONSUMER#{consumer}"}}

    def claim(self, consumer: str, event_id: str) -> bool:
        """True the first time; False if this consumer already has this event."""
        now = int(self._clock())
        try:
            self._db.put_item(
                TableName=self._table,
                Item={
                    **self._key(consumer, event_id),
                    "claimedAt": {"N": str(now)},
                    "ttl": {"N": str(now + self._ttl_s)},
                },
                ConditionExpression="attribute_not_exists(pk)",
            )
        except ClientError as e:
            if e.response["Error"]["Code"] == "ConditionalCheckFailedException":
                return False
            raise
        return True

    def release(self, consumer: str, event_id: str) -> None:
        self._db.delete_item(TableName=self._table, Key=self._key(consumer, event_id))


def idempotent_consumer(store: IdempotencyStore, consumer: str):
    """Decorate an EventBridge-triggered Lambda handler: skip already-seen events."""

    def wrap(fn: Callable[[dict[str, Any], Any], Any]):
        @functools.wraps(fn)
        def handler(event: dict[str, Any], context: Any) -> Any:
            event_id = event["detail"]["eventId"]
            if not store.claim(consumer, event_id):
                log.info("Duplicate event skipped", extra={"eventId": event_id})
                return None
            try:
                return fn(event, context)
            except Exception:
                store.release(consumer, event_id)
                raise

        return handler

    return wrap
