"""Live screen updates over WebSocket (D64, D90).

Each domain event tells the Listing's (and Job's) subscribers that something changed.
Messages carry ids only: screens refetch over REST, which applies need-to-know (D27).
Subscriptions are authorized at subscribe time (`handlers/websocket/messages.py`).
"""

from collections.abc import Callable, Mapping
from typing import Any

# push(subject kwargs, message type, ids) -> None
Push = Callable[[dict[str, str], str, dict[str, str]], None]

LISTING_CHANGED = "listing.changed"
JOB_CHANGED = "job.changed"


def fan_out(event: Mapping[str, Any], push: Push) -> int:
    """Push `listing.changed` to the Listing's subscribers and `job.changed` to the Job's
    (when the event's entity is not the Listing itself). Returns pushes attempted."""
    listing_id, entity_id = event.get("listingId"), event.get("entityId")
    data = {"event": str(event.get("type") or "")}
    sent = 0
    if listing_id:
        push({"listing_id": listing_id}, LISTING_CHANGED, {**data, "listingId": listing_id})
        sent += 1
    if entity_id and entity_id != listing_id:
        # Not every entity is a Job; a subject nobody watches costs one empty query.
        push({"job_id": entity_id}, JOB_CHANGED, {**data, "jobId": entity_id})
        sent += 1
    return sent
