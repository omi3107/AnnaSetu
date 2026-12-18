# 06: Pickup Checklist and pickup Decision

Status: ready-for-agent
Labels: tier:built, jobs-tracking
Spec: `docs/specs/jobs-tracking.md`
Decisions: D6, D10, D85, D89
Blocked by: 02; food-safety 05

**What to build:** At the Donor's place the Volunteer answers the 5-question checklist, the Holding State and the actual Plates, sees any Caution, and decides to accept or reject the food.

- [ ] Pickup screen with checklist, Holding State, actual Plates and Decision sheet; any "No" adds a Reason and shows Caution but never blocks (criterion 10)
- [ ] `POST /jobs/{id}/pickup` runs `evaluate_checklist` and Reassessment; Safe-until only moves earlier (criterion 11)
- [ ] Reject at pickup: Job Rejected at Pickup; Donor and Volunteers on other Jobs alerted; Plates not replanned (criterion 13)
- [ ] Every transition writes an Audit entry and publishes its event so everyone on the Listing is notified (criterion 18)
- [ ] Integration and component tests

## Comments
