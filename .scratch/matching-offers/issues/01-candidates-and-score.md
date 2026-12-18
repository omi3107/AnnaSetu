# 01: Candidate Sites and Match Score

Status: done
Labels: tier:built, matching-offers
Spec: `docs/specs/matching-offers.md`
Decisions: D9, D11, D21, D23, D87, D92
Blocked by: foundation 01; site-ops 01

**What to build:** The pure matching filter and ranking: which Sites can take this food before Safe-until, what each needs for its target Meal Service, and a Match Score with Match Reasons the Donor and Site can read.

- [x] `match_rules` config is a versioned file (weights 35/25/20/10/10/0, radius 10 km, serve buffer 30 min, pickup estimate 15 min, estimated Need factor 0.7, fairness 7 days)
- [x] `candidates` filters Verified, active, not paused, Diet allows a Dish, reheating if needed, arrival before Safe-until, within radius; attaches target Meal Service and Need (uses site-ops `need` / `target_meal_service`)
- [x] No Headcount → estimated Need (capacity × 0.7 − Plates received), Reason says estimated (criterion 5)
- [x] Arrival in the last 30 min before Safe-until → Caution, ranked below equal non-Caution Sites; after Safe-until → excluded (criteria 6, 7)
- [x] `score` scales factors 0–1 across candidates, applies weights, returns Match Reason codes; deterministic (criterion 16)
- [x] All written test-first, table-driven

## Comments
- Domain in `domain/matching.py`; build choices in D102. Site snapshots and route legs are inputs; the service (ticket 04) loads them.
