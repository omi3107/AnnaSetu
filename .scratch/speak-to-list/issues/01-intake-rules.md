# 01: Intake rules

Status: ready-for-agent
Labels: tier:built, speak-to-list
Spec: `docs/specs/speak-to-list.md`
Decisions: D30, D32, D73, D86, D15, D70
Blocked by: foundation 01

**What to build:** The pure listing intake logic: merge each Turn into the draft and decide whether to ask a Follow-up Question or go to review, convert quantities to Plates, set the default pickup window, and check a draft before confirm.

- [ ] Intake config is a versioned file (grams per Plate 400, vague unit words in English + Hindi, key fields, max 3 rounds, confidence 0.7, 120 s, 5 photos, 24 h TTL)
- [ ] `merge_turn`: asks only for missing or vague key fields, at most 3 rounds, Skip → review, never overwrites a Donor-edited field; fields under 70 % are flagged, not asked (criteria 4, 5, 7, 8)
- [ ] `to_plates`: kg and litres ÷ 0.4 rounded down; handi / degh / tray / unknown → vague
- [ ] `default_pickup_window`: now to the earlier of +60 min and Safe-until (criterion 16)
- [ ] `validate_for_confirm`: no photo, no Dish, no Plates, missing or badly formatted caterer licence for Function Organizer / Religious Place without own FSSAI number (criterion 10)
- [ ] All written test-first, table-driven

## Comments
