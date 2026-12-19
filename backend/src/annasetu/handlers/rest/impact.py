"""Signed-in impact routes (api.md §11–12; impact-dashboard 05–07).

`POST /admin/journeys/{listingId}/hide`, `GET /impact/me`, `GET /admin/safety-metrics`.
"""

from annasetu.adapters import wiring
from annasetu.domain.audit import Actor
from annasetu.domain.roles import format_active_role
from annasetu.domain.timefmt import utc_now
from annasetu.handlers.events import impact_aggregator
from annasetu.handlers.rest.common import (
    Event,
    Response,
    api_handler,
    claims,
    header,
    path_param,
    respond,
)
from annasetu.services import accounts, impact
from annasetu.services.errors import ServiceError


def ports() -> impact.ImpactPorts:
    p = impact_aggregator.ports()
    p.uow = wiring.unit_of_work()
    return p


@api_handler
def handler(event: Event) -> Response:
    user_id = claims(event)["sub"]
    membership = accounts.acting_role(
        wiring.account_store(), user_id=user_id, header=header(event, "X-Active-Role")
    )
    actor = Actor(user_id, format_active_role(membership.as_active_role(user_id)))
    who = {"user_id": user_id, "membership": membership}
    route = (event.get("resource"), event.get("httpMethod"))
    match route:
        case ("/admin/journeys/{listingId}/hide", "POST"):
            out = impact.hide_journey(
                ports(), path_param(event, "listingId"), **who, actor=actor, now=utc_now()
            )
        case ("/impact/me", "GET"):
            period = (event.get("queryStringParameters") or {}).get("period")
            out = impact.impact_me(ports(), **who, period=period, now=utc_now())
        case ("/admin/safety-metrics", "GET"):
            period = (event.get("queryStringParameters") or {}).get("period")
            out = impact.safety_metrics(ports(), **who, period=period, now=utc_now())
        case _:
            raise ServiceError(404, "NOT_FOUND", "No such route")
    return respond(200, out)
