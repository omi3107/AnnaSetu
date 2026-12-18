"""Invited-role onboarding and Volunteer settings (api.md §2, §6).

`POST /me/roles/{role}/{scopeId}/onboard`, `GET|PATCH /volunteers/me`,
`POST /volunteers/me/training-complete`.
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
from annasetu.services import accounts, roles
from annasetu.services.errors import ServiceError


@api_handler
def handler(event: Event) -> Response:
    who = claims(event)
    user_id = who["sub"]
    store, uow = wiring.account_store(), wiring.unit_of_work()
    route = (event.get("resource"), event.get("httpMethod"))
    if route == ("/me/roles/{role}/{scopeId}/onboard", "POST"):
        out = roles.onboard(
            store,
            uow,
            user_id=user_id,
            email=who.get("email"),
            role=path_param(event, "role"),
            scope_id=path_param(event, "scopeId"),
            body=json_body(event),
            now=utc_now(),
            vehicles=wiring.vehicles(),
        )
        return respond(200, out)
    membership = accounts.acting_role(store, user_id=user_id, header=header(event, "X-Active-Role"))
    match route:
        case ("/volunteers/me", "GET"):
            out = roles.get_volunteer(store, user_id=user_id, membership=membership)
        case ("/volunteers/me", "PATCH"):
            out = roles.update_volunteer(
                store,
                uow,
                user_id=user_id,
                membership=membership,
                body=json_body(event),
                now=utc_now(),
                vehicles=wiring.vehicles(),
            )
        case ("/volunteers/me/training-complete", "POST"):
            out = roles.complete_training(
                store, uow, user_id=user_id, membership=membership, now=utc_now()
            )
        case _:
            raise ServiceError(404, "NOT_FOUND", "No such route")
    return respond(200, out)
