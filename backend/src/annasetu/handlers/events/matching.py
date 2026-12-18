"""`ListingConfirmed` → first planning round: Shares offered to Sites (matching-offers 04)."""

import logging
from typing import Any

from annasetu.adapters import wiring
from annasetu.adapters.idempotency import idempotent_consumer
from annasetu.domain.timefmt import utc_now
from annasetu.handlers.rest.offers import ports
from annasetu.services.matching import start_matching

log = logging.getLogger(__name__)


def _handle(event: dict[str, Any], context: Any) -> dict[str, str]:  # noqa: ARG001
    listing_id = event["detail"]["listingId"]
    outcome = start_matching(ports(), listing_id, now=utc_now())
    log.info("Matching started", extra={"listingId": listing_id, "outcome": outcome})
    return {"outcome": outcome}


def handler(event: dict[str, Any], context: Any) -> Any:
    return idempotent_consumer(wiring.idempotency_store(), "matching")(_handle)(event, context)
