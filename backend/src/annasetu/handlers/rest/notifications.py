"""In-app inbox for the active role (api.md §10).

`GET /notifications?unread=&actionNeeded=`, `POST /notifications/{id}/read`,
`POST /notifications/read-all`.
"""

from annasetu.adapters import wiring
from annasetu.domain.timefmt import utc_now
from annasetu.handlers.rest.common import (
    Event,
    Response,
    api_handler,
    claims,
    header,
    path_param,
    respond,
)
from annasetu.services import accounts, notifications
from annasetu.services.errors import ServiceError


def _flag(event: Event, name: str) -> bool:
    return ((event.get("queryStringParameters") or {}).get(name) or "").lower() == "true"


@api_handler
def handler(event: Event) -> Response:
    user_id = claims(event)["sub"]
    membership = accounts.acting_role(
        wiring.account_store(), user_id=user_id, header=header(event, "X-Active-Role")
    )
    store, now = wiring.notification_store(), utc_now()
    match (event.get("resource"), event.get("httpMethod")):
        case ("/notifications", "GET"):
            out = notifications.inbox(
                store,
                user_id=user_id,
                membership=membership,
                unread=_flag(event, "unread"),
                action_needed=_flag(event, "actionNeeded"),
                now=now,
            )
        case ("/notifications/{id}/read", "POST"):
            out = notifications.mark_read(
                store, user_id=user_id, notification_id=path_param(event, "id"), now=now
            )
        case ("/notifications/read-all", "POST"):
            out = notifications.read_all(store, user_id=user_id, membership=membership, now=now)
        case _:
            raise ServiceError(404, "NOT_FOUND", "No such route")
    return respond(200, out)
