"""Domain events → notifications (notifications 02, D84). Idempotent on eventId."""

import logging
from typing import Any

from annasetu.adapters import wiring
from annasetu.adapters.idempotency import idempotent_consumer
from annasetu.domain.events import DomainEvent
from annasetu.domain.timefmt import utc_now
from annasetu.services import notifications

log = logging.getLogger(__name__)


def ports() -> notifications.NotifierPorts:
    accounts = wiring.account_store()
    return notifications.NotifierPorts(
        store=wiring.notification_store(),
        listings=wiring.job_store(),
        push_ws=wiring.user_push(),
        users=accounts.user,
        channels=wiring.notification_channels(),
    )


def _handle(event: dict[str, Any], context: Any) -> dict[str, int]:  # noqa: ARG001
    domain_event = DomainEvent.from_dict(event["detail"])
    result = notifications.notify(ports(), domain_event, now=utc_now())
    log.info(
        "Notified",
        extra={"type": domain_event.type, "created": result.created, "closed": result.closed},
    )
    return {"created": result.created, "duplicates": result.duplicates, "closed": result.closed}


def handler(event: dict[str, Any], context: Any) -> Any:
    return idempotent_consumer(wiring.idempotency_store(), "notifier")(_handle)(event, context)
