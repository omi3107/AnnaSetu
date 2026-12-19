"""`JobDelivered` → Plates received for the Site's Meal Service (site-ops 03; D92).

Idempotent on the event id (criterion 11); the record also remembers counted Jobs.
"""

import logging
from typing import Any

from annasetu.adapters import wiring
from annasetu.adapters.idempotency import idempotent_consumer
from annasetu.domain.timefmt import utc_now
from annasetu.handlers.rest.sites import ports
from annasetu.services.sites import count_delivery

log = logging.getLogger(__name__)


def _handle(event: dict[str, Any], context: Any) -> dict[str, str]:  # noqa: ARG001
    detail = event["detail"]
    job_id = str(detail["entityId"])
    outcome = count_delivery(ports(), detail.get("data") or {}, job_id, now=utc_now())
    log.info("Delivery counted", extra={"jobId": job_id, "outcome": outcome})
    return {"outcome": outcome}


def handler(event: dict[str, Any], context: Any) -> Any:
    return idempotent_consumer(wiring.idempotency_store(), "delivery-counter")(_handle)(
        event, context
    )
