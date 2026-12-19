"""Push server events to WebSocket clients (api.md §14).

Every message: `{ type, at, data }` plus `listingId` or `jobId` when it is for a
Subscription. A connection that is gone is cleaned up on the spot.
"""

import json
import logging
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol

from botocore.exceptions import ClientError

from annasetu.adapters.connections import ConnectionStore
from annasetu.domain.timefmt import iso_utc, utc_now

log = logging.getLogger(__name__)


class Sender(Protocol):
    def send(self, connection_id: str, message: Mapping[str, Any]) -> bool:
        """False when the connection no longer exists."""
        ...


class ApiGatewaySender:
    """Wraps the `apigatewaymanagementapi` client for the WebSocket stage."""

    def __init__(self, management_client: Any) -> None:
        self._api = management_client

    def send(self, connection_id: str, message: Mapping[str, Any]) -> bool:
        try:
            self._api.post_to_connection(
                ConnectionId=connection_id, Data=json.dumps(message).encode()
            )
        except ClientError as e:
            if e.response["Error"]["Code"] in ("GoneException", "ForbiddenException"):
                return False
            raise
        return True


def message(
    type: str,  # noqa: A002 - envelope field
    data: Mapping[str, Any],
    *,
    listing_id: str | None = None,
    job_id: str | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    out: dict[str, Any] = {"type": type, "at": iso_utc(now or utc_now()), "data": dict(data)}
    if listing_id:
        out["listingId"] = listing_id
    if job_id:
        out["jobId"] = job_id
    return out


@dataclass
class PushResult:
    sent: int = 0
    removed: int = 0
    failed: int = 0


def push_to_subscribers(
    store: ConnectionStore, sender: Sender, subject: str, msg: Mapping[str, Any]
) -> PushResult:
    """Send `msg` to every connection subscribed to `subject` (`LST#…` / `JOB#…`)."""
    return _send_all(store, sender, store.subscribers(subject), msg)


def push_to_user(
    store: ConnectionStore, sender: Sender, user_id: str, msg: Mapping[str, Any]
) -> PushResult:
    """Send `msg` to every open connection of one user (`notification.*`)."""
    return _send_all(store, sender, store.user_connections(user_id), msg)


def _send_all(
    store: ConnectionStore, sender: Sender, connection_ids: list[str], msg: Mapping[str, Any]
) -> PushResult:
    result = PushResult()
    for connection_id in connection_ids:
        try:
            delivered = sender.send(connection_id, msg)
        except Exception:
            log.exception("Push failed", extra={"connectionId": connection_id})
            result.failed += 1
            continue
        if delivered:
            result.sent += 1
        else:
            store.remove(connection_id)
            result.removed += 1
    return result
