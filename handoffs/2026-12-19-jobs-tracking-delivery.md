# Handoff 2026-12-19: jobs-tracking 08–10

## Status
- Done on `main` (not pushed): jobs-tracking 08, 09, 10. jobs-tracking is 9/10; 05 is still partly done (simulator Lambda waits on the sign-in decision).
- Decision: D104 (Delivery and Site Outcome build details). No new ADR.
- Checks: backend 1080 tests, infra 61, frontend 206 pass; ruff check + format clean; `cdk synth --quiet` and `npm run build` pass.

## What was added
- Domain `domain/jobs.py`: `site_outcome` (SERVED / PARTLY_SERVED / DISCARDED + Reason rules), `outcome_reminder_times` (Safe-until if ahead, 09:00 IST next day). `job_rules_v1`: `handoverReminderMinutes` 10, `outcomeReminderHourIst` 9.
- Permissions: `JOB_DISCARD` (Volunteer own Job, Site In-charge own Site), `ORG_JOBS_VIEW` (Org Admin own Org, Platform Admin).
- Service `services/jobs.py`: `handover` (photo or "Can't take photo" + Reason; tracking stops; `handover-<jobId>` timer), `handover_reminder`, `confirm_delivery` (Decision step DELIVERY; Delivered with `platesDelivered` + Meal Service, or Discarded), `discard` (holder only), `record_site_outcome`, `outcome_reminder` (`outcome-<jobId>-1|2`), `org_active_jobs`. `_move_job` is the shared transition helper (commit + Audit + event + `close_if_done` + cancel Hand-over timer). Job view adds `handedOverAt`, `deliveredAt`, `platesDelivered`, `endReason`, `siteOutcome` (`NOT_RECORDED` until recorded), `platesServed`, `outcomeReason`; Site view adds the Hand-over photo URL.
- Store: `JobStore.org_sites`, `active_site_jobs` (GSI2 per active state).
- API: `POST /jobs/{id}/handover|confirm-delivery|discard|site-outcome` (one route table in `handlers/rest/jobs.py`), `GET /orgs/{orgId}/active-jobs`. Infra routes added.
- Events: `JobHandedOver`, `HandoverNotConfirmed`, `JobDelivered` (`plates`, Meal Service), `JobDiscarded` (`by`, `reason`), `SiteOutcomeRecorded`, `SiteOutcomeReminder`, `DecisionMade`.
- Frontend `features/jobs-tracking`: `PhotoProof` (shared camera / Reason input, also used by Split Proof), `HandoverStep` (Volunteer, incl. discard in transit), `DeliveryCard` (Site: photo, Plates, Spoilage Clock, DecisionSheet), `OutcomeCard` (Site: Served / partly / Discarded + summary), `OrgJobsMap` (exported; Org Admins see it on `/jobs`). Volunteer gets a thank-you with Meals delivered. i18n en/hi.

## Needs the user's OK / decision
- Push to GitHub; deploy (cost: Lambdas, Scheduler group, Location Tracker, Routes v2).
- Simulator sign-in for the ticket 05 Lambda (Cognito admin auth for simulator users + secret in Secrets Manager is one option; security-sensitive).

## Known gaps / risks
- No pushes yet: all notifications are domain events; screens poll every 5 s. Ticket 10's WebSocket box stays open until the Notifier exists.
- site-ops 05 must embed `OrgJobsMap` (ticket 10's last box).
- Impact must count Meals Served from `JobDelivered.plates` and Served from `SiteOutcomeRecorded` only (impact-dashboard tickets).
- `GET /sites/{siteId}/jobs` returns ended Jobs too (needed for the outcome card); may need paging once a Site has many Jobs.
- `close_if_done` still runs after the Job commit (crash in between leaves the Listing open until the next Job ends).

## Next
1. Decide simulator sign-in → jobs-tracking 05 Lambda + demo-stage CDK condition.
2. notifications 01 (turn the Job events above into pushes), site-ops 02 → 05 (embed `OrgJobsMap`), site-ops 03 (Delivery counter), impact-dashboard 01.
