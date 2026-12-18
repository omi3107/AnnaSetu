# 01: Meal Service and Need rules

Status: done
Labels: tier:built, site-ops
Spec: `docs/specs/site-ops.md`
Decisions: D3, D11, D87, D92
Blocked by: foundation 01

**What to build:** The pure rules for when a Site serves food and how much it still needs: which Meal Service is in progress or next, Need per Meal Service, which Meal Service food can reach, and pause state. Matching uses these.

- [x] `meal_service_at(site, t)` handles windows crossing midnight; date = day the window starts (criteria 1, 2)
- [x] `need`: Headcount − Plates received, or capacity × 0.7 − Plates received flagged estimated (criteria 3, 4)
- [x] `target_meal_service`: in progress at arrival, else next starting before Safe-until − 30 min, else none → Caution "outside meal times" (criterion 5)
- [x] `is_paused(site, now)` with auto-resume at the next Meal Service day (criterion 6)
- [x] Meal Service validation rejects overlaps (criterion 10)
- [x] All written test-first, table-driven

## Comments
- Functions take the Site's Meal Services list (not the whole Site) to stay pure; `is_paused` takes `offersPausedUntil`; `pause_until` computes it (D101).
