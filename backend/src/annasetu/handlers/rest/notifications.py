"""In-app inbox for the active role (api.md §10).

`GET /notifications?unread=&actionNeeded=`, `POST /notifications/{id}/read`,
`POST /notifications/read-all`; per user, any role: `POST /me/push-subscriptions`,
`DELETE /me/push-subscriptions/{id}` (D90).
"""

from annasetu.adapters import wiring
from annasetu.domain.timefmt import utc_now
from annasetu.handlers.rest.common import (
    Event,
    Response,
    api_handler,
    claims,
    header,
    json_body,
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
    store, now = wiring.notification_store(), utc_now()
    route = (event.get("resource"), event.get("httpMethod"))
    match route:
        case ("/me/push-subscriptions", "POST"):
            out = notifications.register_push(
                store,
                user_id=user_id,
                body=json_body(event),
                user_agent=header(event, "User-Agent"),
                now=now,
            )
            return respond(201, out)
        case ("/me/push-subscriptions/{id}", "DELETE"):
            notifications.delete_push(
                store, user_id=user_id, subscription_id=path_param(event, "id")
            )
            return respond(204)
    membership = accounts.acting_role(
        wiring.account_store(), user_id=user_id, header=header(event, "X-Active-Role")
    )
    match route:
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
