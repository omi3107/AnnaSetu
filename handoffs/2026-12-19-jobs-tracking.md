# Handoff 2026-12-19: jobs-tracking 01–07

## Status
- Done on `main` (not pushed): jobs-tracking 01, 02, 03, 04, 06, 07. 05 partly. 08–10 not started (stopped to keep context; all unblocked except 09 needs 08).
- Tests: backend 1023, infra 59, frontend 192 pass; ruff clean; `cdk synth --quiet` and `npm run build` pass.
- Decisions: D103 (Jobs build details), ADR 0005 (Job timers on EventBridge Scheduler instead of a Step Functions loop).

## What exists now
- Domain `domain/jobs.py`: Job transitions, `share_progress`, `claim`, `realert_wait`, `tracking_leg`, `may_watch`, `arrival_due`, `arrival_caution`, `evaluate_checklist`, `split_duty`. `domain/route_walk.py` (simulator). Rules in `config/job_rules_v1.json`.
- Adapters: `job_store.py` (Jobs, GSI2/3/4/5 reads, `set_fields`), `job_scheduler.py` (one Scheduler group, kinds), `tracker.py` (Amazon Location Tracker + `FakeTracker`).
- Service `services/jobs.py`: open Shares, Claim, release, Job views (exact address only to own Volunteer), alert loop (`alert_round`, `handle_job_timer`), Start trip, positions, role-filtered tracking views, pickup (+ Reassessment, Decision), `close_if_done` (Share Completed → Listing Closed → `matching.cancel_clock`), Split Proof + job photo uploads.
- API (`handlers/rest/jobs.py`): `GET /orgs/{orgId}/open-shares`, `POST /shares/{id}/claim`, `GET /jobs/{id}`, `POST /jobs/{id}/release|start-trip|positions|pickup|split-proof`, `GET /jobs/{id}/position`, `GET /volunteers/me/jobs`, `GET /listings/{id}/jobs`, `GET /sites/{siteId}/jobs`; `POST /uploads` kinds `SPLIT_PROOF|HANDOVER`. Consumer `handlers/events/jobs.py` (ShareAccepted, JobReleased), timer `handlers/scheduler/job_timer.py`.
- Infra (`ApiStack._jobs`): Jobs, JobAlerts, JobTimer Lambdas; `annasetu-jobs-<stage>` schedule group + role; Tracker `annasetu-jobs-<stage>`; Routes v2, clock, offer, media grants.
- Frontend `features/jobs-tracking`: role-aware `/jobs` (Volunteer: open Shares, Claim sheet, training gate, Job screen with Start trip, tracking + Wake Lock, pickup checklist, Split Proof; Site In-charge: incoming Jobs), `ListingTracking` on the Donor's listing page, `LiveMap` (MapLibre). Polls 5 s.
- Simulator: `annasetu/simulator.py` + `scripts/simulate_job.py` (deployed API with an ID token, or in-process).

## Needs the user's OK / decision
- Push to GitHub; deploy (new Lambdas, Scheduler group, Location Tracker, Routes v2 calls cost money).
- Simulator Lambda (ticket 05): seeded Volunteers sign in by email code, a Lambda can't read it. Option: Cognito admin auth for simulator users only, secret in Secrets Manager (security-sensitive, needs your OK). Until then run the script with a token from a real demo sign-in.

## Known gaps / risks
- Pushes (`share.needsVolunteers`, `job.position`, `job.arrivalCaution`, `job.splitProof`, `job.checkCarefully`) wait for the Notifier; events are emitted, screens poll.
- Unverified on devices: Wake Lock / GPS when the screen locks; Tracker history retention; Routes v2 `Simple` geometry in ap-south-1.
- `close_if_done` runs after the Job commit; a crash between leaves the Listing Matched until the next Job ends.
- Hand-over / Delivery / discard not built yet: Jobs end only by drop-out or reject at pickup today.

## Next
1. jobs-tracking 08 (Hand-over + photo, Delivery Decision, discard, Hand-over reminder kind on the Job timer; call `close_if_done` after each end).
2. jobs-tracking 09 (Site Outcome + reminders), 10 (Org Admin active map; reuse `LiveMap`, `tracking_view`).
3. Decide simulator sign-in, then 05 Lambda + demo-stage CDK condition.
