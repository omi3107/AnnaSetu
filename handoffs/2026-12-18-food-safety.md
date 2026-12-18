# Handoff · food-safety · 2026-12-18

**Branch:** `feat/food-safety` (from `main`, not pushed, not merged).

## Status
- Done: 01 Safety Rules v1 + `assess`, 05 Reassessment, 06 FSSAI Label.
- Partly done: 02 preview, 03 confirm + Decision, 04 Spoilage Clock. What is left and what unblocks it is in each ticket's `## Comments`.
- New: `backend/src/annasetu/services/food_safety.py` (ADR 0003), D94 (build details), clock-alert Lambda + schedule group + scheduler role (CDK, synth only).

## Verified
Backend 224 tests, ruff clean · infra 33 tests, `cdk synth` OK · frontend 87 tests, `npm run build` OK.

## Next
- When speak-to-list 02 + accounts-roles 02 land: wire `PATCH /listings/{id}` → `preview_listing`, `POST /listings/{id}/confirm` → `confirm_listing` (+ `validate_for_confirm`, `grant_clock_scheduling`), `GET /listings/{id}/label` → `get_label`.
- Withdraw / close flows call `cancel_clock_alerts`. Pickup API (jobs-tracking) calls `reassess_listing`. Notifier consumes `DecisionMade`, `ClockAlert`, `ListingReassessed`.
