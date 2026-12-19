# 10: Org Admin active Jobs map

Status: done
Labels: tier:built, jobs-tracking
Spec: `docs/specs/jobs-tracking.md`
Decisions: D27, D92
Blocked by: 04

**What to build:** An Org Admin sees all active Jobs of their Organization on one live map, with each Volunteer's leg and Expected Arrival.

- [x] Map of active Jobs, filtered server-side to the Org Admin's Organization
- [x] Live positions via WebSocket; "last seen" when stale
- [x] Used inside the site-ops Org overview (site-ops 05)
- [x] Integration and component tests

## Comments
- Done: `GET /orgs/{orgId}/active-jobs` (`ORG_JOBS_VIEW`: Org Admin own Org, Platform Admin) returns own Sites + active Jobs with leg, position (stale flag → "last seen") and Expected Arrival. `OrgJobsMap` shows it; Org Admins open it from the Jobs page.
- Live positions: polled every 5 s, not WebSocket. The Notifier (WebSocket push) isn't built yet; per the jobs-tracking brief screens poll. Box stays open until the Notifier lands (D103).
- Embedding: `OrgJobsMap` is exported from `features/jobs-tracking`; site-ops 05 (blocked by this ticket) embeds it in the Org overview. Box stays open for that ticket.
- 2026-12-19 (notifications session): live positions now over WebSocket. Each position post pushes ids-only `job.changed` / `listing.changed` to subscribers (D106); `OrgJobsMap` watches each active Job plus the inbox, refetches on a push, polls every 5 s while the socket is down, and sweeps for new Jobs every 30 s while live. Left: embedding in the Org overview (site-ops 05), so Status stays open.
- 2026-12-19 (site-ops session): embedded in `OrgOverviewPage` (site-ops 05). Done.
