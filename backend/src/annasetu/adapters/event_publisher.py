"""Publish domain events to the EventBridge bus `annasetu-domain-<stage>` (D84).

Failed entries are retried with backoff; what still fails goes to the SQS
dead-letter queue (alarmed) so it can be replayed. If even that fails, the full
event is logged as an error. Publishing never raises: the state change it
announces is already saved.
"""

import json
import logging
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

from botocore.exceptions import BotoCoreError, ClientError

from annasetu.domain.events import DomainEvent

log = logging.getLogger(__name__)

EVENT_SOURCE = "annasetu"
_BATCH = 10  # PutEvents limit


@dataclass
class PublishResult:
    published: list[str] = field(default_factory=list)
    dead_lettered: list[str] = field(default_factory=list)
    lost: list[str] = field(default_factory=list)  # logged in full; see module doc


class EventBridgePublisher:
    def __init__(
        self,
        events_client: Any,
        sqs_client: Any,
        *,
        bus_name: str,
        dead_letter_url: str,
        max_attempts: int = 3,
        base_delay_s: float = 0.1,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._events = events_client
        self._sqs = sqs_client
        self._bus = bus_name
        self._dlq = dead_letter_url
        self._attempts = max_attempts
        self._delay = base_delay_s
        self._sleep = sleep

    def publish(self, events: Sequence[DomainEvent]) -> PublishResult:
        result = PublishResult()
        for start in range(0, len(events), _BATCH):
            self._publish_batch(list(events[start : start + _BATCH]), result)
        return result

    def _entry(self, event: DomainEvent) -> dict[str, Any]:
        return {
            "EventBusName": self._bus,
            "Source": EVENT_SOURCE,
            "DetailType": event.type,
            "Detail": json.dumps(event.to_dict(), default=str),
        }

    def _publish_batch(self, batch: list[DomainEvent], result: PublishResult) -> None:
        pending = batch
        error = "unknown"
        for attempt in range(self._attempts):
            if attempt:
                self._sleep(self._delay * 2 ** (attempt - 1))
            try:
                response = self._events.put_events(Entries=[self._entry(e) for e in pending])
            except (ClientError, BotoCoreError) as e:
                error = str(e)
                continue
            failed = []
            for event, entry in zip(pending, response.get("Entries", []), strict=False):
                if entry.get("ErrorCode"):
                    failed.append(event)
                    error = f"{entry['ErrorCode']}: {entry.get('ErrorMessage', '')}"
                else:
                    result.published.append(event.event_id)
            pending = failed
            if not pending:
                return
        for event in pending:
            self._dead_letter(event, error, result)

    def _dead_letter(self, event: DomainEvent, error: str, result: PublishResult) -> None:
        body = {"reason": "PUBLISH_FAILED", "error": error, "entry": self._entry(event)}
        try:
            self._sqs.send_message(QueueUrl=self._dlq, MessageBody=json.dumps(body))
            result.dead_lettered.append(event.event_id)
            log.warning("Domain event dead-lettered", extra={"eventId": event.event_id})
        except (ClientError, BotoCoreError):
            result.lost.append(event.event_id)
            log.exception("Domain event could not be dead-lettered", extra={"body": body})
