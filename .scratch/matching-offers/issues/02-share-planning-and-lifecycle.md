# 02: Share planning, Reply Window and lifecycle

Status: ready-for-agent
Labels: tier:built, matching-offers
Spec: `docs/specs/matching-offers.md`
Decisions: D24, D74, D75, D87, D88
Blocked by: 01

**What to build:** The pure rules that split food into Shares, set how long a Site has to reply, and say which Share and Listing states are allowed.

- [ ] `plan_shares`: up to 3 Shares, none above a Site's Need, none under 20, never split under 40 Plates; remainder → Top-up or Donor decides (criteria 1, 2)
- [ ] Diet-restricted Dishes only to Sites that allow them (criterion 3); divisible Dishes by Plate ratio; Indivisible Dish to every Share at the Plate ratio (criterion 4)
- [ ] `reply_window`: min(10 min, 15 % of time left), floor 3 min (criterion 8)
- [ ] Share lifecycle transitions per D75/D88; invalid → `INVALID_TRANSITION`
- [ ] `listing_state(shares, jobs, discardedPlates)` per D75
- [ ] All written test-first, table-driven; same input → same plan (criterion 16)

## Comments
