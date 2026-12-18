# 02: Preview Verdict on a draft

Status: done
Labels: tier:built, food-safety
Spec: `docs/specs/food-safety.md`
Decisions: D5, D6, D83, D85
Blocked by: 01; foundation 02, 03, 04; speak-to-list 02; accounts-roles 02

**What to build:** While a Donor edits a draft Listing, they see a preview Verdict card (Verdict, Reasons, Safe-until) that updates on each change, before they confirm.

- [x] Draft edit API returns a preview Verdict from `assess`; no Audit entry is written (criterion 13)
- [x] Verdict card shows Safe / Caution / Unsafe with Reasons in Hindi and English, and all UI states from the spec
- [x] Worst-case assumptions are visible on the card (e.g. "Cooked time not known, assumed 19:00")
- [x] Service integration tests for preview; component tests for the card states
- [x] Route integration test for the draft edit API (blocked: speak-to-list 02, accounts-roles 02)

## Comments

2026-12-18: Partly done on `feat/food-safety`.
- Done: `services.food_safety.preview_listing` (preview from `assess`, nothing written, integration-tested incl. criterion 13 and worst-case Reasons); `VerdictCard` with all spec states, hi/en, 7 component tests.
- Left: the `PATCH /listings/{id}` route handler (save the draft edit, return `preview_listing`) and its route-level integration test. Unblocked by speak-to-list 02 (draft edit) and accounts-roles 02 (sign-in + active role).

2026-12-18: Route part done on `main`: `PATCH /listings/{id}` returns `{ listing, preview, problems }` (preview is null until a Dish exists, D96); route tests check the preview and that no Audit entry is written (`tests/integration/test_listings_api.py`).
