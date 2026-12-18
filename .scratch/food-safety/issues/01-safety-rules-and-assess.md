# 01: Safety Rules v1 and assess

Status: done
Labels: tier:built, food-safety
Spec: `docs/specs/food-safety.md`
Decisions: D5, D7, D17, D31, D71, D85
Blocked by: foundation 01

**What to build:** The pure rules engine: given Dishes, Cooked Time, Holding States, on-display flag and `now`, it returns a Verdict, Reasons, Safe-until and the Rules Version, using the versioned Safety Rules v1 file.

- [x] Safety Rules v1 is a versioned config file (limits, High-risk Food Categories, Discard List in English + Hindi, Caution triggers)
- [x] `assess` is pure and test-first (table-driven); the riskiest Dish decides Safe-until
- [x] Spec acceptance criteria 1–10 and 18 pass as tests
- [x] Worst-case defaults (Cooked Time unknown, Holding State unknown, category unknown) each add their Reason
- [x] Boundaries tested: exactly 60 min left, exactly at Safe-until, per-Dish Holding State override

## Comments

2026-12-18: Done on `feat/food-safety`. `config/safety_rules_v1.json`, `domain/safety.py` (`assess`, `SafetyRules`), 37 table-driven tests in `tests/unit/test_safety_assess.py`. Build choices recorded in D94.
