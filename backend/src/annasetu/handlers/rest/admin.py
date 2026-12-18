"""Platform Admin (api.md §12): `GET /admin/{donors|orgs}`, `POST /admin/{…}/{id}/status`."""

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
from annasetu.services import accounts, admin
from annasetu.services.errors import ServiceError


@api_handler
def handler(event: Event) -> Response:
    user_id = claims(event)["sub"]
    store = wiring.account_store()
    membership = accounts.acting_role(store, user_id=user_id, header=header(event, "X-Active-Role"))
    kind = (event.get("resource") or "").split("/")[2] if event.get("resource") else ""
    who = {"user_id": user_id, "membership": membership, "kind": kind}
    match event.get("httpMethod"), (event.get("resource") or "").endswith("/status"):
        case "GET", False:
            status = (event.get("queryStringParameters") or {}).get("status")
            return respond(200, admin.list_status(store, **who, status=status))
        case "POST", True:
            out = admin.set_status(
                store,
                wiring.unit_of_work(),
                **who,
                entity_id=path_param(event, "id"),
                body=json_body(event),
                now=utc_now(),
            )
            return respond(200, out)
    raise ServiceError(404, "NOT_FOUND", "No such route")
