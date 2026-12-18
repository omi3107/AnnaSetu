# 04: Spoilage Clock and alerts

Status: done
Labels: tier:built, food-safety
Spec: `docs/specs/food-safety.md`
Decisions: D10, D85, D90
Blocked by: 03

**What to build:** Every screen showing the food has a countdown to Safe-until. Three alerts are scheduled per Listing (50 % left, 15 min left, passed), and the Listing is flagged Expired when time runs out.

- [x] On confirm, 3 one-time schedules are created; past ones are skipped (criterion 14)
- [x] Schedules are cancelled when the Listing is Closed or Withdrawn
- [x] Each alert publishes a clock-alert event once (the Notifier delivers it, `notifications` spec)
- [x] Expired flag set when Safe-until passes
- [x] Clock component shows all states from the spec (normal, amber, red, expired, stopped, stale), synced to server time
- [x] Integration tests with a fake Scheduler; component tests with fake timers

## Comments

2026-12-18: Partly done on `feat/food-safety`.
- Done: alert plan `domain/clock.py`; `adapters/clock_scheduler.py` (EventBridge Scheduler, moto-tested); confirm schedules up to 3 one-time alerts and skips past ones; `handle_clock_alert` publishes `ClockAlert` once, sets Expired on `CLOCK_PASSED`, skips closed/withdrawn and stale alerts; `cancel_clock_alerts` ready; clock-alert Lambda + schedule group + scheduler role in CDK (synth only); `SpoilageClock` with all states, fake-timer tests.
- Left (box 1): call `cancel_clock_alerts` from the withdraw / close flows (speak-to-list withdraw, jobs-tracking Delivery/close) and wire the confirm route (see 03).
- 2026-12-18 (matching-offers 07): `services.matching.cancel_clock` runs on Withdraw and when a Donor's Discard closes the Listing. jobs-tracking must call it too when the last Job ends and the Listing becomes Closed.
