"""$connect: remember who is on this connection (24 h TTL)."""

from typing import Any

from annasetu.adapters import wiring
from annasetu.adapters.connections import ConnectionStore
from annasetu.handlers.websocket.common import caller


def connect(event: dict[str, Any], *, store: ConnectionStore) -> dict[str, Any]:
    store.save(event["requestContext"]["connectionId"], caller(event))
    return {"statusCode": 200}


def handler(event: dict[str, Any], context: Any) -> dict[str, Any]:  # noqa: ARG001
    return connect(event, store=wiring.connection_store())
