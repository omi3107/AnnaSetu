"""Offers for the Site In-charge (api.md §5).

`GET /sites/{siteId}/offers?state=`, `POST /shares/{id}/accept|reject|cancel`,
`POST /listings/{id}/remainder|withdraw`.
"""

import os
from typing import Any

from annasetu.adapters import wiring
from annasetu.domain.audit import Actor
from annasetu.domain.roles import format_active_role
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
from annasetu.services import accounts, matching
from annasetu.services.errors import ServiceError

SHARE_STATES = ("OFFERED", "ACCEPTED", "REJECTED", "TIMED_OUT", "WITHDRAWN", "CANCELLED")


def ports() -> matching.MatchingPorts:
    return matching.MatchingPorts(
        uow=wiring.unit_of_work(),
        listings=wiring.listing_store(),
        store=wiring.matching_store(),
        travel=wiring.travel(),
        offers=wiring.offer_scheduler(),
        rules=wiring.match_rules(),
        clock=wiring.clock_scheduler() if os.environ.get("CLOCK_SCHEDULE_GROUP") else None,
    )


@api_handler
def handler(event: Event) -> Response:
    user_id = claims(event)["sub"]
    membership = accounts.acting_role(
        wiring.account_store(), user_id=user_id, header=header(event, "X-Active-Role")
    )
    actor = Actor(user_id, format_active_role(membership.as_active_role(user_id)))
    route = (event.get("resource"), event.get("httpMethod"))
    match route:
        case ("/sites/{siteId}/offers", "GET"):
            state = ((event.get("queryStringParameters") or {}).get("state") or "OFFERED").upper()
            if state not in SHARE_STATES:
                raise ServiceError(400, "VALIDATION_FAILED", "Unknown state")
            site_id = path_param(event, "siteId")

            def inbox() -> dict[str, Any]:
                return matching.list_offers(
                    wiring.matching_store(),
                    wiring.listing_store(),
                    site_id,
                    user_id=user_id,
                    membership=membership,
                    state=state,
                )

            out = inbox()  # authorizes first
            if state == "OFFERED" and matching.expire_overdue_offers(
                ports(), site_id, now=utc_now()
            ):
                out = inbox()
        case ("/shares/{id}/accept", "POST"):
            body = json_body(event)
            result = matching.accept_share(
                ports(),
                path_param(event, "id"),
                user_id=user_id,
                membership=membership,
                actor=actor,
                decision=body.get("decision"),
                reason=body.get("reason"),
                plates=body.get("plates"),
                now=utc_now(),
            )
            out = {"share": result.share, "remainder": result.remainder}
        case ("/shares/{id}/reject", "POST") | ("/shares/{id}/cancel", "POST"):
            rejecting = route[0].endswith("reject")
            use_case = matching.reject_share if rejecting else matching.cancel_share
            out = use_case(
                ports(),
                path_param(event, "id"),
                user_id=user_id,
                membership=membership,
                actor=actor,
                reason=json_body(event).get("reason"),
                now=utc_now(),
            )
        case ("/listings/{id}/withdraw", "POST"):
            out = matching.withdraw_listing(
                ports(),
                path_param(event, "id"),
                user_id=user_id,
                membership=membership,
                actor=actor,
                reason=json_body(event).get("reason"),
                now=utc_now(),
            )
        case ("/listings/{id}/remainder", "POST"):
            body = json_body(event)
            out = matching.decide_remainder(
                ports(),
                path_param(event, "id"),
                user_id=user_id,
                membership=membership,
                actor=actor,
                action=body.get("action"),
                reason=body.get("reason"),
                now=utc_now(),
            )
        case _:
            raise ServiceError(404, "NOT_FOUND", "No such route")
    return respond(200, out)
