"""Donor sign-up and terms (api.md §2).

`POST /me/roles/donor`, `GET /terms/current`, `POST /me/terms`.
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
    respond,
)
from annasetu.services import accounts, donors
from annasetu.services.errors import ServiceError


@api_handler
def handler(event: Event) -> Response:
    route = (event.get("resource"), event.get("httpMethod"))
    if route == ("/terms/current", "GET"):
        language = (event.get("queryStringParameters") or {}).get("lang")
        return respond(200, donors.current_terms(wiring.terms(), language))
    who = claims(event)
    store, uow = wiring.account_store(), wiring.unit_of_work()
    match route:
        case ("/me/roles/donor", "POST"):
            out = donors.sign_up(
                store,
                uow,
                user_id=who["sub"],
                email=who.get("email"),
                body=json_body(event),
                now=utc_now(),
                types=wiring.donor_types(),
                terms=wiring.terms(),
            )
            return respond(201, out)
        case ("/me/terms", "POST"):
            membership = accounts.acting_role(
                store, user_id=who["sub"], header=header(event, "X-Active-Role")
            )
            out = donors.accept_terms(
                store,
                uow,
                user_id=who["sub"],
                membership=membership,
                body=json_body(event),
                now=utc_now(),
                terms=wiring.terms(),
            )
            return respond(200, out)
    raise ServiceError(404, "NOT_FOUND", "No such route")
