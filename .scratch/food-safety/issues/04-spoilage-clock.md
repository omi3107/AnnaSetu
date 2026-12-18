# 04: Spoilage Clock and alerts

Status: ready-for-agent
Labels: tier:built, food-safety
Spec: `docs/specs/food-safety.md`
Decisions: D10, D85, D90
Blocked by: 03

**What to build:** Every screen showing the food has a countdown to Safe-until. Three alerts are scheduled per Listing (50 % left, 15 min left, passed), and the Listing is flagged Expired when time runs out.

- [ ] On confirm, 3 one-time schedules are created; past ones are skipped; schedules are cancelled when the Listing is Closed or Withdrawn (criterion 14)
- [ ] Each alert publishes a clock-alert event once (the Notifier delivers it, `notifications` spec)
- [ ] Expired flag set when Safe-until passes
- [ ] Clock component shows all states from the spec (normal, amber, red, expired, stopped, stale), synced to server time
- [ ] Integration tests with a fake Scheduler; component tests with fake timers

## Comments
