# 03: Delivery counter

Status: ready-for-agent
Labels: tier:built, site-ops
Spec: `docs/specs/site-ops.md`
Decisions: D46, D84, D92
Blocked by: 01; foundation 04; jobs-tracking 08

**What to build:** Each confirmed Delivery adds its Plates to the right Meal Service of the Site, so Need goes down as food arrives.

- [ ] On `JobDelivered`, adds actual Plates to `meal_service_at(site, deliveredAt)`'s Headcount record; creates it flagged estimated if missing (criteria 1, 2)
- [ ] Idempotent on event id (criterion 11)
- [ ] Need never shows below 0; extra Plates still count in Impact
- [ ] Integration tests

## Comments
