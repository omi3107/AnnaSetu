# 05: Reassessment at pickup

Status: done
Labels: tier:built, food-safety
Spec: `docs/specs/food-safety.md`
Decisions: D85, D89
Blocked by: 01, 04

**What to build:** When a Volunteer judges the Holding State at pickup, the rules run again. Safe-until can only move earlier, alerts are rescheduled and everyone on the Listing is notified. The pickup screen itself is in `jobs-tracking`.

- [x] `reassess` is pure and test-first; a later Safe-until is never applied (criterion 16)
- [x] A service used by the pickup API stores the new Verdict snapshot, writes Audit, reschedules alerts and publishes an event (criterion 15)
- [x] Integration tests cover earlier, unchanged and already-expired cases

## Comments

2026-12-18: Done on `feat/food-safety`. `domain.safety.reassess` (9 tests), `services.food_safety.reassess_listing` (integration tests: earlier, unchanged, expired, draft). The pickup route that calls it belongs to jobs-tracking.
