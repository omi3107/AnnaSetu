"""Jobs for Volunteers and people on a Job (api.md §7).

`GET /orgs/{orgId}/open-shares`, `POST /shares/{id}/claim`, `GET /jobs/{id}`,
`POST /jobs/{id}/release`, `GET /volunteers/me/jobs`, `POST /jobs/{id}/start-trip`,
`POST /jobs/{id}/positions`, `GET /jobs/{id}/position`, `GET /listings/{id}/jobs`,
`GET /sites/{siteId}/jobs`, `POST /jobs/{id}/pickup`, `POST /jobs/{id}/split-proof`,
`POST /jobs/{id}/handover`, `POST /jobs/{id}/confirm-delivery`, `POST /jobs/{id}/discard`,
`POST /jobs/{id}/site-outcome`, `GET /orgs/{orgId}/active-jobs`.
"""

import os

from annasetu.adapters import wiring
from annasetu.domain.audit import Actor
from annasetu.domain.roles import format_active_role
from annasetu.domain.timefmt import utc_now
from annasetu.handlers.rest import offers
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
from annasetu.services import accounts, jobs
from annasetu.services.errors import ServiceError


def ports() -> jobs.JobsPorts:
    return jobs.JobsPorts(
        uow=wiring.unit_of_work(),
        listings=wiring.listing_store(),
        store=wiring.job_store(),
        rules=wiring.job_rules(),
        timers=wiring.job_scheduler(),
        tracker=wiring.tracker(),
        travel=wiring.travel(),
        serve_buffer=wiring.match_rules().serve_buffer,
        safety_rules=wiring.safety_rules(),
        matching=offers.ports(),
        media=wiring.media_store() if os.environ.get("MEDIA_BUCKET") else None,
        live=wiring.subject_push(),
    )


# `POST /jobs/{id}/<step>` with a JSON body: (ports, job_id, who, actor, body, now).
_JOB_STEPS = {
    "/jobs/{id}/pickup": jobs.pickup,
    "/jobs/{id}/split-proof": jobs.split_proof,
    "/jobs/{id}/handover": jobs.handover,
    "/jobs/{id}/confirm-delivery": jobs.confirm_delivery,
    "/jobs/{id}/discard": jobs.discard,
    "/jobs/{id}/site-outcome": jobs.record_site_outcome,
}


@api_handler
def handler(event: Event) -> Response:
    user_id = claims(event)["sub"]
    membership = accounts.acting_role(
        wiring.account_store(), user_id=user_id, header=header(event, "X-Active-Role")
    )
    actor = Actor(user_id, format_active_role(membership.as_active_role(user_id)))
    who = {"user_id": user_id, "membership": membership}
    route = (event.get("resource"), event.get("httpMethod"))
    step = _JOB_STEPS.get(route[0] or "") if route[1] == "POST" else None
    if step is not None:
        out = step(
            ports(),
            path_param(event, "id"),
            **who,
            actor=actor,
            body=json_body(event),
            now=utc_now(),
        )
        return respond(200, out)
    match route:
        case ("/orgs/{orgId}/open-shares", "GET"):
            out = jobs.open_shares(ports(), path_param(event, "orgId"), **who)
        case ("/shares/{id}/claim", "POST"):
            out = jobs.claim_share(
                ports(),
                path_param(event, "id"),
                **who,
                actor=actor,
                plates=json_body(event).get("plates"),
                now=utc_now(),
            )
        case ("/jobs/{id}", "GET"):
            out = jobs.get_job(ports(), path_param(event, "id"), **who)
        case ("/jobs/{id}/release", "POST"):
            out = jobs.release_job(
                ports(),
                path_param(event, "id"),
                **who,
                actor=actor,
                reason=json_body(event).get("reason"),
                now=utc_now(),
            )
        case ("/volunteers/me/jobs", "GET"):
            out = jobs.my_jobs(ports(), **who)
        case ("/jobs/{id}/start-trip", "POST"):
            out = jobs.start_trip(
                ports(), path_param(event, "id"), **who, actor=actor, now=utc_now()
            )
        case ("/jobs/{id}/positions", "POST"):
            out = jobs.post_positions(
                ports(), path_param(event, "id"), **who, body=json_body(event), now=utc_now()
            )
        case ("/jobs/{id}/position", "GET"):
            out = jobs.get_position(ports(), path_param(event, "id"), **who, now=utc_now())
        case ("/listings/{id}/jobs", "GET"):
            out = jobs.listing_jobs(ports(), path_param(event, "id"), **who, now=utc_now())
        case ("/orgs/{orgId}/active-jobs", "GET"):
            out = jobs.org_active_jobs(ports(), path_param(event, "orgId"), **who, now=utc_now())
        case ("/sites/{siteId}/jobs", "GET"):
            out = jobs.site_jobs(ports(), path_param(event, "siteId"), **who, now=utc_now())
        case _:
            raise ServiceError(404, "NOT_FOUND", "No such route")
    return respond(200, out)
