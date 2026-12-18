# 01: Meal Service and Need rules

Status: ready-for-agent
Labels: tier:built, site-ops
Spec: `docs/specs/site-ops.md`
Decisions: D3, D11, D87, D92
Blocked by: foundation 01

**What to build:** The pure rules for when a Site serves food and how much it still needs: which Meal Service is in progress or next, Need per Meal Service, which Meal Service food can reach, and pause state. Matching uses these.

- [ ] `meal_service_at(site, t)` handles windows crossing midnight; date = day the window starts (criteria 1, 2)
- [ ] `need`: Headcount − Plates received, or capacity × 0.7 − Plates received flagged estimated (criteria 3, 4)
- [ ] `target_meal_service`: in progress at arrival, else next starting before Safe-until − 30 min, else none → Caution "outside meal times" (criterion 5)
- [ ] `is_paused(site, now)` with auto-resume at the next Meal Service day (criterion 6)
- [ ] Meal Service validation rejects overlaps (criterion 10)
- [ ] All written test-first, table-driven

## Comments
