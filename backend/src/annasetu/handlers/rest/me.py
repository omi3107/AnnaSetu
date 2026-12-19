"""GET /me, PATCH /me: profile + RoleMemberships (api.md §2, D91).

PUT /me/notification-prefs {email, push} (D90).
"""

from annasetu.adapters import wiring
from annasetu.domain.timefmt import utc_now
from annasetu.handlers.rest.common import Event, Response, api_handler, claims, json_body, respond
from annasetu.services import accounts
from annasetu.services.errors import ServiceError


@api_handler
def handler(event: Event) -> Response:
    who = claims(event)
    store, uow = wiring.account_store(), wiring.unit_of_work()
    if event.get("resource") == "/me/notification-prefs":
        if event.get("httpMethod") != "PUT":
            raise ServiceError(405, "METHOD_NOT_ALLOWED", "Use PUT")
        me = accounts.set_notification_prefs(
            store, uow, user_id=who["sub"], body=json_body(event), now=utc_now()
        )
        return respond(200, me)
    match event.get("httpMethod"):
        case "GET":
            me = accounts.get_me(
                store, uow, user_id=who["sub"], email=who.get("email"), now=utc_now()
            )
        case "PATCH":
            me = accounts.update_me(
                store, uow, user_id=who["sub"], patch=json_body(event), now=utc_now()
            )
        case _:
            raise ServiceError(405, "METHOD_NOT_ALLOWED", "Use GET or PATCH")
    return respond(200, me)
