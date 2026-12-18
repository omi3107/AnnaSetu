# 03: Confirm Listing with Decision

Status: done
Labels: tier:built, food-safety
Spec: `docs/specs/food-safety.md`
Decisions: D6, D10, D61, D84, D85
Blocked by: 02

**What to build:** A Donor confirms a Listing. The shared Decision recorder and Decision sheet ("I accept" / "I reject" + Reason) are built here and reused by Offers, pickup and delivery. Unsafe or Expired food needs an explicit accept with a Reason.

- [x] Confirm stores the Verdict snapshot with Rules Version and writes `VERDICT_SET` + the Decision to the Audit Log (criterion 12)
- [x] Unsafe/Expired confirm without accept + Reason returns `422 ACCEPT_REQUIRED`; nothing changes (criterion 11)
- [x] Confirm runs `validate_for_confirm` (speak-to-list 01) and returns `422 VALIDATION` with the problems (speak-to-list criteria 9–10)
- [x] Reject without a Reason returns `400 REASON_REQUIRED` (D94) (criterion 17)
- [x] `DecisionMade` and `ListingConfirmed` events are published
- [x] Decision sheet covers all UI states in the spec (submitting, 409 conflict, error, offline "Connect to decide")
- [x] Decision recorder unit tests; service integration tests; component tests
- [x] Route integration tests for confirm (blocked: speak-to-list 02, accounts-roles 02)

## Comments

2026-12-18: Partly done on `feat/food-safety`.
- Done: Decision recorder `domain/decision.py` (15 unit tests); `services.food_safety.confirm_listing` stores the Verdict snapshot + Rules Version, writes `VERDICT_SET` + `DECISION_MADE`, publishes `DecisionMade` + `ListingConfirmed`, `ACCEPT_REQUIRED` leaves nothing changed, reject without Reason → `400 REASON_REQUIRED` (api.md code, D94); `DecisionSheet` with all states, 10 component tests.
- Left: `validate_for_confirm` call (speak-to-list 01); `POST /listings/{id}/confirm` route handler (auth, Idempotency-Key, error mapping of `DecisionError`/`ServiceError`) and its route-level tests (accounts-roles 02, speak-to-list 02); give the confirm Lambda `grant_state_changes` + `ApiStack.grant_clock_scheduling`.

2026-12-18: Route part done on `main`: `POST /listings/{id}/confirm` checks problems first (`422 VALIDATION_FAILED` + `details.fields`), maps `DecisionError` (400/422), removes the draft `ttl`; Listings Lambda has `grant_state_changes` + `grant_clock_scheduling` (infra tests). Repeat confirm gives `409 INVALID_TRANSITION`, not a replay of the first result (no shared POST idempotency yet).
