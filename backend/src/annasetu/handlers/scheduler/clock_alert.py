"""EventBridge Scheduler target: one Spoilage Clock alert fired (D85, D90).

Input `{listingId, kind, safeUntil}` (see `adapters.clock_scheduler`). Publishes
`ClockAlert` once; the Notifier delivers it. Skips closed and stale alerts.
"""

import logging
from typing import Any

from annasetu.adapters import wiring
from annasetu.domain.timefmt import utc_now
from annasetu.services.food_safety import handle_clock_alert

log = logging.getLogger(__name__)


def handler(event: dict[str, Any], context: Any) -> dict[str, str]:  # noqa: ARG001
    outcome = handle_clock_alert(
        wiring.unit_of_work(), wiring.listing_store(), event, now=utc_now()
    )
    log.info("Clock alert", extra={"listingId": event.get("listingId"), "outcome": outcome})
    return {"outcome": outcome}
