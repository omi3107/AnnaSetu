# 05: Reassessment at pickup

Status: ready-for-agent
Labels: tier:built, food-safety
Spec: `docs/specs/food-safety.md`
Decisions: D85, D89
Blocked by: 01, 04

**What to build:** When a Volunteer judges the Holding State at pickup, the rules run again. Safe-until can only move earlier, alerts are rescheduled and everyone on the Listing is notified. The pickup screen itself is in `jobs-tracking`.

- [ ] `reassess` is pure and test-first; a later Safe-until is never applied (criterion 16)
- [ ] A service used by the pickup API stores the new Verdict snapshot, writes Audit, reschedules alerts and publishes an event (criterion 15)
- [ ] Integration tests cover earlier, unchanged and already-expired cases

## Comments
