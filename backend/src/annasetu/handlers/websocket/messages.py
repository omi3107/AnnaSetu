"""Client → server actions: `subscribe`, `unsubscribe`, `ping` (api.md §14).

Subscribe is checked server-side with the caller's active role (D27). A Listing
or Job the caller may not see is answered like one that does not exist.
"""

import json
from typing import Any

from annasetu.adapters import wiring
from annasetu.adapters.connections import ConnectionStore, subject_key
from annasetu.adapters.listing_access import ListingAccessReader
from annasetu.domain.access import can_watch_job, can_watch_listing
from annasetu.domain.roles import ActiveRole
from annasetu.handlers.websocket.common import caller, reply


def _target(body: dict[str, Any]) -> dict[str, str] | None:
    listing_id, job_id = body.get("listingId"), body.get("jobId")
    if isinstance(listing_id, str) and listing_id and not job_id:
        return {"listingId": listing_id}
    if isinstance(job_id, str) and job_id and not listing_id:
        return {"jobId": job_id}
    return None


def _may_watch(viewer: ActiveRole, target: dict[str, str], reader: ListingAccessReader) -> bool:
    if "listingId" in target:
        listing = reader.listing(target["listingId"])
        return listing is not None and can_watch_listing(viewer, listing)
    found = reader.job(target["jobId"])
    return found is not None and can_watch_job(viewer, *found)


def _error(code: str, message: str, target: dict[str, str] | None = None) -> dict[str, Any]:
    return reply({"type": "error", "data": {"code": code, "message": message, **(target or {})}})


def handle(
    event: dict[str, Any], *, store: ConnectionStore, reader: ListingAccessReader
) -> dict[str, Any]:
    try:
        body = json.loads(event.get("body") or "{}")
    except json.JSONDecodeError:
        return _error("VALIDATION_FAILED", "Body must be JSON")
    if not isinstance(body, dict):
        return _error("VALIDATION_FAILED", "Body must be a JSON object")
    action = body.get("action")
    connection_id = event["requestContext"]["connectionId"]

    if action == "ping":
        return reply({"type": "pong"})
    if action not in ("subscribe", "unsubscribe"):
        return _error("VALIDATION_FAILED", "Unknown action")

    target = _target(body)
    if target is None:
        return _error("VALIDATION_FAILED", "Give exactly one of listingId, jobId")
    subject = subject_key(listing_id=target.get("listingId"), job_id=target.get("jobId"))

    if action == "unsubscribe":
        store.unsubscribe(connection_id, subject)
        return reply({"type": "unsubscribed", "data": target})

    if not _may_watch(caller(event), target, reader):
        return _error("NOT_FOUND", "Not found", target)
    store.subscribe(connection_id, subject)
    return reply({"type": "subscribed", "data": target})


def handler(event: dict[str, Any], context: Any) -> dict[str, Any]:  # noqa: ARG001
    return handle(event, store=wiring.connection_store(), reader=wiring.listing_access())
