# 03: Volunteer alert loop

Status: done
Labels: tier:built, jobs-tracking
Spec: `docs/specs/jobs-tracking.md`
Decisions: D25, D34, D88, D89
Blocked by: 02

**What to build:** When a Site accepts, Available Volunteers of its Organization are alerted, and re-alerted until every Plate is claimed or the Share ends.

- [x] Workflow per accepted Share: alert Available Volunteers (`share.needsVolunteers`), wait min(5 min, 15 % of time left), repeat while Plates are unclaimed (criterion 1)
- [x] Unavailable Volunteers are not alerted; a release restarts alerts (criterion 6)
- [x] Stops when fully claimed, Cancelled or Withdrawn
- [x] Integration tests with a fake workflow clock

## Comments

Built on EventBridge Scheduler timers instead of a Step Functions workflow (ADR 0005). Alerts are `ShareNeedsVolunteers` events + Audit; pushes wait for the Notifier, screens poll 5 s.
