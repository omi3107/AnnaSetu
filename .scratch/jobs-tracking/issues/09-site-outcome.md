# 09: Site Outcome and reminders

Status: ready-for-agent
Labels: tier:built, jobs-tracking
Spec: `docs/specs/jobs-tracking.md`
Decisions: D53, D89
Blocked by: 08

**What to build:** After Delivery, the Site In-charge records whether the food was served or discarded, now or later; reminders follow until they do.

- [ ] `POST /jobs/{id}/site-outcome` (Served / partly / Discarded with Reason)
- [ ] Reminders at Safe-until and 09:00 IST next day, each checks state before sending (criterion 16)
- [ ] No outcome shows as "not recorded" and never counts as Served
- [ ] Integration and component tests

## Comments
