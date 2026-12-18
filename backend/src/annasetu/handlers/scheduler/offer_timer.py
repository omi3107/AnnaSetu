"""EventBridge Scheduler target: an Offer reminder or timeout fired (ADR 0004).

Input `{shareId, listingId, kind, replyBy}` (see `adapters.offer_scheduler`).
Acts only while the Share is still Offered; a timeout replans its Plates.
"""

import logging
import os
from typing import Any

from annasetu.domain.timefmt import utc_now
from annasetu.handlers.rest.offers import ports
from annasetu.services.matching import handle_offer_timer

log = logging.getLogger(__name__)


def handler(event: dict[str, Any], context: Any) -> dict[str, str]:
    # Replans schedule new timers on this same Lambda: its own ARN (no infra cycle).
    arn = getattr(context, "invoked_function_arn", None)
    if arn:
        os.environ.setdefault("OFFER_TIMER_TARGET_ARN", arn)
    outcome = handle_offer_timer(ports(), event, now=utc_now())
    log.info("Offer timer", extra={"shareId": event.get("shareId"), "outcome": outcome})
    return {"outcome": outcome}
