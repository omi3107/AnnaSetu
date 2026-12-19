"""Domain events → Volunteer alerts (jobs-tracking 03).

`ShareAccepted` starts the alert loop; `JobReleased` restarts it because Plates
are unclaimed again (D88).
"""

import logging
from typing import Any

from annasetu.adapters import wiring
from annasetu.adapters.idempotency import idempotent_consumer
from annasetu.domain.timefmt import utc_now
from annasetu.handlers.rest.jobs import ports
from annasetu.services.jobs import alert_round

log = logging.getLogger(__name__)


def _share_id(detail: dict[str, Any]) -> str:
    if detail["type"] == "ShareAccepted":
        return str(detail["entityId"])
    return str(detail["data"]["shareId"])


def _handle(event: dict[str, Any], context: Any) -> dict[str, str]:  # noqa: ARG001
    detail = event["detail"]
    share_id = _share_id(detail)
    outcome = alert_round(ports(), share_id, now=utc_now())
    log.info("Volunteer alerts", extra={"shareId": share_id, "outcome": outcome})
    return {"outcome": outcome}


def handler(event: dict[str, Any], context: Any) -> Any:
    return idempotent_consumer(wiring.idempotency_store(), "jobs-alerts")(_handle)(event, context)
