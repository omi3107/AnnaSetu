# 0005 · Job timers on EventBridge Scheduler, not a Step Functions workflow per Share

Status: Accepted · 2026-12-19 · Revises the "Volunteer alert loop (Step Functions, per accepted Share)" and "Reminders" in `docs/specs/jobs-tracking.md`; follows ADR 0004

## Context
The spec planned a Step Functions loop per accepted Share: alert Volunteers, wait min(5 min, 15 % of time left), repeat while Plates are unclaimed. Hand-over and Site Outcome reminders were already planned on one-time EventBridge Scheduler schedules. Offers moved to Scheduler in ADR 0004 for the same reasons: the waits are fixed times and every decision is a conditional write.

## Decision
- One schedule group `annasetu-jobs-<stage>` and one job-timer Lambda for every Job timer. The payload's `kind` picks the action (`ALERT` now; Hand-over and Site Outcome reminders join it).
- Alert loop: `ShareAccepted` and `JobReleased` events start a round (consumer `JobAlerts`). A round re-reads the Share; while it is Accepted with unclaimed Plates it records `VOLUNTEERS_ALERTED` (Audit) and emits `ShareNeedsVolunteers` with the Available Volunteers of the Site's Org as recipients, then schedules `alert-<shareId>` at `now + realert_wait` (Job Rules). Otherwise it deletes the timer and stops.
- A Claim that takes the last Plates deletes the timer. A late or repeated timer is harmless: it re-checks state.

## Consequences
- No state machines; one tested Scheduler adapter per timer family, tested with a fake.
- The Notifier (notifications spec) turns `ShareNeedsVolunteers` into pushes; until then screens poll every 5 s.
- A lost schedule stops re-alerts for that Share until the next `JobReleased`; acceptable for the demo, alarm on Scheduler errors in production.
