"""Domain events → Stats counters (impact-dashboard 02; D46, criterion 8).

Exactly once per `eventId`: the Stats write and its marker share one transaction.
"""

import logging
from typing import Any

from annasetu.adapters import wiring
from annasetu.services import impact

log = logging.getLogger(__name__)


def ports() -> impact.ImpactPorts:
    return impact.ImpactPorts(
        stats=wiring.stats_store(),
        listings=wiring.listing_store(),
        jobs=wiring.job_store(),
        accounts=wiring.account_store(),
        rules=wiring.impact_rules(),
        travel=wiring.travel(),
    )


def handler(event: dict[str, Any], context: Any) -> dict[str, str]:  # noqa: ARG001
    detail = event["detail"]
    outcome = impact.aggregate(ports(), detail)
    log.info("Impact aggregated", extra={"eventId": detail.get("eventId"), "outcome": outcome})
    return {"outcome": outcome}
