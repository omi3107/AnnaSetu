"""EventBridge Scheduler target for Site timers (site-ops 04).

`{kind: PLAN_HEADCOUNT_REMINDERS}` comes from the daily recurring schedule; it creates
one-time `{kind: HEADCOUNT_REMINDER, siteId, date, mealServiceId}` timers that call
this same Lambda. Each reminder re-checks Headcount before notifying.
"""

import logging
import os
from typing import Any

from annasetu.adapters import wiring
from annasetu.domain.timefmt import utc_now
from annasetu.handlers.rest.sites import ports
from annasetu.services.sites import handle_site_timer

log = logging.getLogger(__name__)


def handler(event: dict[str, Any], context: Any) -> dict[str, str]:
    arn = getattr(context, "invoked_function_arn", None)
    if arn:  # reminders target this same Lambda: its own ARN (no infra cycle)
        os.environ.setdefault("SITE_TIMER_TARGET_ARN", arn)
    outcome = handle_site_timer(ports(), wiring.site_scheduler(), event, now=utc_now())
    log.info("Site timer", extra={"kind": event.get("kind"), "outcome": outcome})
    return {"outcome": outcome}
