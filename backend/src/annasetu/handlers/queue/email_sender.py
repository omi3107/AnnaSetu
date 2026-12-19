"""Email outbox (SQS) → SNS (notifications 03, D81).

A failed message is reported back so SQS retries only it; after 3 receives it
moves to the dead-letter queue, whose alarm fires (criterion 13).
"""

import json
import logging
from typing import Any

from annasetu.adapters import wiring
from annasetu.adapters.email import EmailSender

log = logging.getLogger(__name__)


def send_batch(sender: EmailSender, event: dict[str, Any]) -> dict[str, list[dict[str, str]]]:
    failures = []
    for record in event.get("Records", []):
        try:
            msg = json.loads(record["body"])
            sender.send(msg["userId"], msg["subject"], msg["body"])
        except Exception:
            log.exception("Email not sent", extra={"messageId": record.get("messageId")})
            failures.append({"itemIdentifier": record["messageId"]})
    return {"batchItemFailures": failures}


def handler(event: dict[str, Any], context: Any) -> dict[str, list[dict[str, str]]]:  # noqa: ARG001
    return send_batch(wiring.email_sender(), event)
