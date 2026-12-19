"""Site operations (api.md §6; site-ops 02).

`GET|PATCH /sites/{siteId}`, `PUT /sites/{siteId}/headcount/{date}/{mealServiceId}`,
`POST /sites/{siteId}/pause`.
"""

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
from annasetu.services import accounts, sites
from annasetu.services.errors import ServiceError


def ports() -> sites.SitesPorts:
    return sites.SitesPorts(
        uow=wiring.unit_of_work(), store=wiring.matching_store(), rules=wiring.match_rules()
    )


@api_handler
def handler(event: Event) -> Response:
    user_id = claims(event)["sub"]
    membership = accounts.acting_role(
        wiring.account_store(), user_id=user_id, header=header(event, "X-Active-Role")
    )
    actor = Actor(user_id, format_active_role(membership.as_active_role(user_id)))
    who = {"user_id": user_id, "membership": membership}
    site_id = path_param(event, "siteId")
    match (event.get("resource"), event.get("httpMethod")):
        case ("/sites/{siteId}", "GET"):
            out = sites.get_site(ports(), site_id, **who, now=utc_now())
        case ("/sites/{siteId}", "PATCH"):
            out = sites.update_settings(
                ports(), site_id, **who, actor=actor, body=json_body(event), now=utc_now()
            )
        case ("/sites/{siteId}/headcount/{date}/{mealServiceId}", "PUT"):
            out = sites.set_headcount(
                ports(),
                site_id,
                path_param(event, "date"),
                path_param(event, "mealServiceId"),
                **who,
                actor=actor,
                body=json_body(event),
                now=utc_now(),
            )
        case ("/sites/{siteId}/pause", "POST"):
            out = sites.set_pause(
                ports(), site_id, **who, actor=actor, body=json_body(event), now=utc_now()
            )
        case _:
            raise ServiceError(404, "NOT_FOUND", "No such route")
    return respond(200, out)
