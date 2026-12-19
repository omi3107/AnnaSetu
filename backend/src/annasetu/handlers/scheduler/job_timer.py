"""EventBridge Scheduler target for Job timers (ADR 0005).

Input `{kind, ...}` (see `adapters.job_scheduler`). Each kind re-checks state
before acting, so a late or repeated timer does nothing harmful.
"""

import logging
import os
from typing import Any

from annasetu.domain.timefmt import utc_now
from annasetu.handlers.rest.jobs import ports
from annasetu.services.jobs import handle_job_timer

log = logging.getLogger(__name__)


def handler(event: dict[str, Any], context: Any) -> dict[str, str]:
    # Next rounds schedule this same Lambda: its own ARN (no infra cycle).
    arn = getattr(context, "invoked_function_arn", None)
    if arn:
        os.environ.setdefault("JOB_TIMER_TARGET_ARN", arn)
    outcome = handle_job_timer(ports(), event, now=utc_now())
    log.info("Job timer", extra={"kind": event.get("kind"), "outcome": outcome})
    return {"outcome": outcome}
