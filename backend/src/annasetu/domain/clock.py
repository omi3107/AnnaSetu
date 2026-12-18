"""Spoilage Clock alerts: when to warn the current holder (D85, D90).

Up to three one-time alerts per Listing: at 50 % of the time from confirm to
Safe-until, 15 min before, and when Safe-until passes. Alerts already in the
past are skipped; a 50 % alert that would come after the 15 min one is dropped.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

CLOCK_50, CLOCK_15, CLOCK_PASSED = "CLOCK_50", "CLOCK_15", "CLOCK_PASSED"
KINDS = (CLOCK_50, CLOCK_15, CLOCK_PASSED)


@dataclass(frozen=True)
class ClockAlert:
    kind: str
    at: datetime


def plan_clock_alerts(
    *,
    confirmed_at: datetime,
    safe_until: datetime,
    now: datetime,
    half_fraction: float = 0.5,
    minutes_before: int = 15,
) -> list[ClockAlert]:
    half = confirmed_at + (safe_until - confirmed_at) * half_fraction
    soon = safe_until - timedelta(minutes=minutes_before)
    alerts = []
    if half < soon:
        alerts.append(ClockAlert(CLOCK_50, half))
    alerts += [ClockAlert(CLOCK_15, soon), ClockAlert(CLOCK_PASSED, safe_until)]
    return [a for a in alerts if a.at > now]


def schedule_name(listing_id: str, kind: str) -> str:
    """EventBridge Scheduler name (≤ 64 chars, [0-9A-Za-z-_.])."""
    return f"clock-{listing_id}-{kind}"
