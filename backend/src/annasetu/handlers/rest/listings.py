"""Listings REST routes (api.md §3): create/edit/read drafts, confirm, FSSAI Label.

One Lambda routes by API Gateway resource + method. Every route resolves the
`X-Active-Role` membership first; the service checks access server-side (D27).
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
from annasetu.handlers.rest.offers import ports as offer_ports
from annasetu.services import accounts, intake, listings, matching
from annasetu.services.errors import ServiceError


@api_handler
def handler(event: Event) -> Response:
    user_id = claims(event)["sub"]
    store, account_store = wiring.listing_store(), wiring.account_store()
    membership = accounts.acting_role(
        account_store, user_id=user_id, header=header(event, "X-Active-Role")
    )
    who = {"user_id": user_id, "membership": membership}
    rules = {
        "intake": wiring.intake_rules(),
        "types": wiring.donor_types(),
        "rules": wiring.safety_rules(),
    }
    now = utc_now()
    route = (event.get("resource"), event.get("httpMethod"))
    match route:
        case ("/listings", "POST"):
            out = listings.create_draft(
                account_store,
                store,
                wiring.unit_of_work(),
                **who,
                idempotency_key=header(event, "Idempotency-Key"),
                now=now,
                intake=rules["intake"],
            )
            return respond(201, out)
        case ("/listings/{id}", "GET"):
            out = listings.get_listing(
                account_store,
                store,
                wiring.listing_access(),
                **who,
                listing_id=path_param(event, "id"),
                now=now,
                **rules,
                shares=lambda lid: matching.shares_view(wiring.matching_store(), lid),
            )
        case ("/listings/{id}", "PATCH"):
            listing_id, patch = path_param(event, "id"), json_body(event)
            current = store.load(listing_id)
            if current and current.meta.get("state") != "DRAFT" and set(patch) == {"plates"}:
                # Confirmed Listing: lower Plates only (D75), Offers shrink.
                out = matching.reduce_plates(
                    offer_ports(),
                    listing_id,
                    **who,
                    actor=Actor(user_id, format_active_role(membership.as_active_role(user_id))),
                    plates=patch["plates"],
                    now=now,
                )
                return respond(200, out)
            out = listings.edit_draft(
                account_store,
                store,
                wiring.media_store(),
                **who,
                listing_id=listing_id,
                patch=patch,
                now=now,
                **rules,
            )
        case ("/listings/{id}/confirm", "POST"):
            out = listings.confirm(
                account_store,
                store,
                wiring.unit_of_work(),
                wiring.clock_scheduler(),
                **who,
                listing_id=path_param(event, "id"),
                body=json_body(event),
                now=now,
                **rules,
                current_terms=wiring.terms().version,
                idempotency_key=header(event, "Idempotency-Key"),
            )
        case ("/listings/{id}/label", "GET"):
            out = listings.get_label(
                account_store,
                store,
                wiring.listing_access(),
                **who,
                listing_id=path_param(event, "id"),
            )
        case ("/listings/{id}/voice-turns", "POST"):
            out = intake.submit_turn(
                account_store,
                store,
                wiring.media_store(),
                wiring.event_publisher(),
                wiring.transcriber(),
                **who,
                listing_id=path_param(event, "id"),
                body=json_body(event),
                now=now,
                ai_config=wiring.intake_ai_config(),
                spend=wiring.spend_meter(),
            )
            return respond(202, out)
        case ("/listings/{id}/voice-turns/skip", "POST"):
            out = intake.skip(
                account_store, store, **who, listing_id=path_param(event, "id"), now=now
            )
        case _:
            raise ServiceError(405, "METHOD_NOT_ALLOWED", "Route not supported")
    return respond(200, out)
