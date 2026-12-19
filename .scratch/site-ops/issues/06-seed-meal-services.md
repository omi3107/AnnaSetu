# 06: Seed Meal Services and Headcounts

Status: done
Labels: tier:built, site-ops
Spec: `docs/specs/site-ops.md`
Decisions: D62, D92, D93, D107
Blocked by: accounts-roles 07

**What to build:** The demo seed gives every Site its Meal Services and a demo-evening Headcount, with one Site left empty to show estimated Need.

- [x] Seed data: night shelters Dinner 19:00–01:00; community kitchens Lunch 12:00–15:00 and Dinner 19:00–22:00 (our assumption, noted in the spec)
- [x] Headcounts seeded for the demo evening on some Sites; one left empty
- [x] Loaded by the accounts-roles seed loader; re-runnable

## Comments
- All six seeded Sites are DUSIB night shelters, so all get Dinner 19:00–01:00; the community-kitchen template is in `world.json` but unused (D107).
- Run `scripts/seed.py --demo-date <IST date of the demo evening>`; seeding after midnight for that evening needs the earlier date. Not run against real AWS (deploy pending).
