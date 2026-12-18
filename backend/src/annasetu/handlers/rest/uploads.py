"""POST /uploads: presigned PUT for one draft photo (api.md §3)."""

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
from annasetu.services import accounts, listings


@api_handler
def handler(event: Event) -> Response:
    user_id = claims(event)["sub"]
    account_store = wiring.account_store()
    membership = accounts.acting_role(
        account_store, user_id=user_id, header=header(event, "X-Active-Role")
    )
    out = listings.create_upload(
        account_store,
        wiring.listing_store(),
        wiring.media_store(),
        user_id=user_id,
        membership=membership,
        body=json_body(event),
        now=utc_now(),
    )
    return respond(201, out)
