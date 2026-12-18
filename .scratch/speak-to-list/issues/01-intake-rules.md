# 01: Intake rules

Status: done
Labels: tier:built, speak-to-list
Spec: `docs/specs/speak-to-list.md`
Decisions: D30, D32, D73, D86, D15, D70
Blocked by: foundation 01

**What to build:** The pure listing intake logic: merge each Turn into the draft and decide whether to ask a Follow-up Question or go to review, convert quantities to Plates, set the default pickup window, and check a draft before confirm.

- [x] Intake config is a versioned file (grams per Plate 400, vague unit words in English + Hindi, key fields, max 3 rounds, confidence 0.7, 120 s, 5 photos, 24 h TTL)
- [x] `merge_turn`: asks only for missing or vague key fields, at most 3 rounds, Skip → review, never overwrites a Donor-edited field; fields under 70 % are flagged, not asked (criteria 4, 5, 7, 8)
- [x] `to_plates`: kg and litres ÷ 0.4 rounded down; handi / degh / tray / unknown → vague
- [x] `default_pickup_window`: now to the earlier of +60 min and Safe-until (criterion 16)
- [x] `validate_for_confirm`: no photo, no Dish, no Plates, missing or badly formatted caterer licence for Function Organizer / Religious Place without own FSSAI number (criterion 10)
- [x] All written test-first, table-driven

## Comments

Done 2026-12-18: `domain/intake.py` (`merge_turn`, `to_plates`, `default_pickup_window`, `validate_for_confirm`), config `intake.json`. A question covers at most 2 key fields (`maxFieldsPerQuestion`). Quantity counts as known once Plates are known (from kg/litres/grams/plates, or typed by the Donor). Confirm problems are field errors (`photos`, `dishes`, `plates`, `catererLicence…`) for `422 VALIDATION_FAILED`.
