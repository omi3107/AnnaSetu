"""Runs extraction for a Speak-to-List Turn (speak-to-list 03, 05).

Two EventBridge triggers: `IntakeTurnSubmitted` on the domain bus (typed Turn) and
Transcribe "Job State Change" on the default bus (recorded Turn). Both are safe to
redeliver: a Turn already processed is skipped.
"""

import logging
from typing import Any

from annasetu.adapters import wiring
from annasetu.domain.timefmt import utc_now
from annasetu.services import intake

log = logging.getLogger(__name__)


def handler(event: dict[str, Any], context: Any) -> None:  # noqa: ARG001
    detail = event.get("detail") or {}
    common = {
        "now": utc_now(),
        "intake_rules": wiring.intake_rules(),
        "safety_rules": wiring.safety_rules(),
        "ai_config": wiring.intake_ai_config(),
    }
    store, media = wiring.listing_store(), wiring.media_store()
    model, voice, notify = wiring.intake_model(), wiring.intake_voice(), wiring.listing_push()
    if event.get("source") == "aws.transcribe":
        intake.transcription_done(
            store,
            media,
            model,
            voice,
            notify,
            job_name=detail.get("TranscriptionJobName", ""),
            status=detail.get("TranscriptionJobStatus", ""),
            **common,
        )
        return
    if event.get("detail-type") != "IntakeTurnSubmitted":
        log.warning("Unexpected event", extra={"type": event.get("detail-type")})
        return
    intake.process_turn(
        store,
        model,
        voice,
        media,
        notify,
        listing_id=detail["listingId"],
        turn=int(detail["data"]["turn"]),
        transcript=None,
        **common,
    )
