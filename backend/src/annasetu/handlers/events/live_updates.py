"""EventBridge → WebSocket: tell watching screens to refetch (services.live_updates).

No idempotency store: a repeated push only causes one extra refetch.
"""

import logging
from typing import Any

from annasetu.adapters import wiring
from annasetu.services import live_updates

log = logging.getLogger(__name__)


def handler(event: dict[str, Any], _context: Any) -> dict[str, int]:
    detail = event.get("detail") or {}
    try:
        sent = live_updates.fan_out(detail, wiring.subject_push())
    except Exception:
        # Best effort: screens keep polling every 5 s when pushes don't arrive.
        log.exception("Live update push failed", extra={"type": detail.get("type")})
        sent = 0
    return {"sent": sent}
