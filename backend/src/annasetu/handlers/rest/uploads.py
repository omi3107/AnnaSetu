"""POST /uploads: presigned PUT for one draft photo, voice recording, Split Proof or
Hand-over photo (api.md §3)."""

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
from annasetu.services import accounts, intake, jobs, listings


@api_handler
def handler(event: Event) -> Response:
    user_id = claims(event)["sub"]
    account_store = wiring.account_store()
    membership = accounts.acting_role(
        account_store, user_id=user_id, header=header(event, "X-Active-Role")
    )
    body = json_body(event)
    if body.get("kind") in jobs.JOB_PHOTO_KINDS:  # Split Proof / Hand-over (jobs-tracking)
        out = jobs.create_job_upload(
            wiring.job_store(),
            wiring.media_store(),
            user_id=user_id,
            membership=membership,
            body=body,
            now=utc_now(),
        )
        return respond(201, out)
    create = intake.create_audio_upload if body.get("kind") == "AUDIO" else listings.create_upload
    out = create(
        account_store,
        wiring.listing_store(),
        wiring.media_store(),
        user_id=user_id,
        membership=membership,
        body=body,
        now=utc_now(),
    )
    return respond(201, out)
