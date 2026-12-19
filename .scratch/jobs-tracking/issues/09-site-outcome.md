# 09: Site Outcome and reminders

Status: done
Labels: tier:built, jobs-tracking
Spec: `docs/specs/jobs-tracking.md`
Decisions: D53, D89
Blocked by: 08

**What to build:** After Delivery, the Site In-charge records whether the food was served or discarded, now or later; reminders follow until they do.

- [x] `POST /jobs/{id}/site-outcome` (Served / partly / Discarded with Reason)
- [x] Reminders at Safe-until and 09:00 IST next day, each checks state before sending (criterion 16)
- [x] No outcome shows as "not recorded" and never counts as Served
- [x] Integration and component tests

## Comments
- Done. Outcomes: `SERVED`, `PARTLY_SERVED` (`platesServed` 1…delivered−1) and `DISCARDED`; anything short of all served needs a Reason. Recorded once (`409 OUTCOME_ALREADY_RECORDED`).
- Reminders are Job timers `outcome-<jobId>-1|2` (Safe-until if still ahead, 09:00 IST the day after Delivery); each re-reads the Job and skips once recorded. Times in `job_rules_v1` (`outcomeReminderHourIst`).
- Job view shows `siteOutcome: NOT_RECORDED` until recorded. The Impact funnel itself is the impact-dashboard feature: it should count Served only from `SiteOutcomeRecorded`.
