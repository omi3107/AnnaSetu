"""$disconnect: drop the connection and its subscriptions."""

from typing import Any

from annasetu.adapters import wiring
from annasetu.adapters.connections import ConnectionStore


def disconnect(event: dict[str, Any], *, store: ConnectionStore) -> dict[str, Any]:
    store.remove(event["requestContext"]["connectionId"])
    return {"statusCode": 200}


def handler(event: dict[str, Any], context: Any) -> dict[str, Any]:  # noqa: ARG001
    return disconnect(event, store=wiring.connection_store())
