"""Org Admin overview (site-ops 05; D27, D78, D92; criterion 12).

One read per Organization: own Sites (today's Meal Services, Headcount, Need, pause,
pending Offers, gaps), Volunteers (Available / on a Job / off), active Job count and the
caller's alerts + Decisions feed. Only the caller's own Organization (server-side, D27).
The Organization part is cached 15 s per Lambda container; the feed is per user.
"""

import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from annasetu.adapters.job_store import JobStore
from annasetu.adapters.matching_store import MatchingStore
from annasetu.adapters.notification_store import NotificationStore
from annasetu.domain.jobs import ACTIVE_JOB_STATES
from annasetu.domain.matching import MatchRules
from annasetu.domain.meal_service import parse_meal_services, service_day
from annasetu.domain.permissions import Membership, Resource
from annasetu.services.accounts import authorize
from annasetu.services.notifications import view as notification_view
from annasetu.services.sites import active_pause, load_headcounts, meal_service_rows

CACHE_SECONDS = 15
FEED_LIMIT = 20


@dataclass
class OverviewPorts:
    sites: MatchingStore
    jobs: JobStore
    notifications: NotificationStore
    users: Callable[[str], Mapping[str, Any] | None]
    rules: MatchRules
    cache: dict[str, tuple[float, dict[str, Any]]] = field(default_factory=dict)
    monotonic: Callable[[], float] = time.monotonic


def _site_row(ports: OverviewPorts, site: Mapping[str, Any], now: datetime) -> dict[str, Any]:
    day = service_day(parse_meal_services(site.get("mealServices")), now)
    rows = meal_service_rows(
        site,
        load_headcounts(ports.sites, site["siteId"], day - timedelta(days=1)),
        now=now,
        rules=ports.rules,
    )
    current = next((r for r in rows if r["current"]), None)
    pending = len(ports.sites.site_shares(site["siteId"], "OFFERED"))
    until = active_pause(site, now)
    return {
        "siteId": site["siteId"],
        "name": site.get("name"),
        "area": site.get("area"),
        "sensitive": bool(site.get("sensitive")),
        "paused": until is not None,
        "offersPausedUntil": until.isoformat() if until else None,
        "today": rows,
        "next": current,
        "pendingOffers": pending,
        "gaps": {
            "missingHeadcount": bool(current and current["headcount"] is None),
            "unansweredOffers": pending > 0,
        },
    }


def _org_part(ports: OverviewPorts, org_id: str, now: datetime) -> dict[str, Any]:
    sites = ports.jobs.org_sites(org_id)
    on_job: set[str] = set()
    active = 0
    for s in sites:
        for job in ports.jobs.active_site_jobs(s["siteId"], sorted(ACTIVE_JOB_STATES)):
            if job.get("orgId") == org_id:
                active += 1
                on_job.add(job["volunteerId"])
    volunteers = []
    for v in ports.jobs.org_volunteers(org_id):
        user_id = v["sk"].removeprefix("VOL#")
        status = "ON_JOB" if user_id in on_job else "AVAILABLE" if v.get("available") else "OFF"
        name = (ports.users(user_id) or {}).get("name") or None
        volunteers.append(
            {"userId": user_id, "name": name, "vehicle": v.get("vehicle"), "status": status}
        )
    return {
        "orgId": org_id,
        "sites": [_site_row(ports, s, now) for s in sites],
        "volunteers": volunteers,
        "activeJobs": active,
    }


def org_overview(
    ports: OverviewPorts, org_id: str, *, user_id: str, membership: Membership, now: datetime
) -> dict[str, Any]:
    """`GET /orgs/{orgId}/overview` (api.md §12)."""
    authorize(user_id, membership, "ORG_OVERVIEW_VIEW", Resource(org_ids={org_id}))
    hit = ports.cache.get(org_id)
    if hit and ports.monotonic() - hit[0] < CACHE_SECONDS:
        org = hit[1]
    else:
        org = _org_part(ports, org_id, now)
        ports.cache[org_id] = (ports.monotonic(), org)
    feed = ports.notifications.inbox(
        user_id,
        role=membership.role,
        scope_id=membership.scope_id,
        now_epoch=int(now.timestamp()),
        limit=FEED_LIMIT,
    )
    return {**org, "feed": [notification_view(n) for n in feed]}
