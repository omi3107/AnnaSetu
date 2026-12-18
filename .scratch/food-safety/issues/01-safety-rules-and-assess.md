# 01: Safety Rules v1 and assess

Status: ready-for-agent
Labels: tier:built, food-safety
Spec: `docs/specs/food-safety.md`
Decisions: D5, D7, D17, D31, D71, D85
Blocked by: foundation 01

**What to build:** The pure rules engine: given Dishes, Cooked Time, Holding States, on-display flag and `now`, it returns a Verdict, Reasons, Safe-until and the Rules Version, using the versioned Safety Rules v1 file.

- [ ] Safety Rules v1 is a versioned config file (limits, High-risk Food Categories, Discard List in English + Hindi, Caution triggers)
- [ ] `assess` is pure and test-first (table-driven); the riskiest Dish decides Safe-until
- [ ] Spec acceptance criteria 1–10 and 18 pass as tests
- [ ] Worst-case defaults (Cooked Time unknown, Holding State unknown, category unknown) each add their Reason
- [ ] Boundaries tested: exactly 60 min left, exactly at Safe-until, per-Dish Holding State override

## Comments
