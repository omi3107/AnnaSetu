# 02: Preview Verdict on a draft

Status: ready-for-agent
Labels: tier:built, food-safety
Spec: `docs/specs/food-safety.md`
Decisions: D5, D6, D83, D85
Blocked by: 01; foundation 02, 03, 04; speak-to-list typed-form Draft ticket; accounts-roles sign-in + active-role ticket

**What to build:** While a Donor edits a draft Listing, they see a preview Verdict card (Verdict, Reasons, Safe-until) that updates on each change, before they confirm.

- [ ] Draft edit API returns a preview Verdict from `assess`; no Audit entry is written (criterion 13)
- [ ] Verdict card shows Safe / Caution / Unsafe with Reasons in Hindi and English, and all UI states from the spec
- [ ] Worst-case assumptions are visible on the card (e.g. "Cooked time not known, assumed 19:00")
- [ ] Integration test for the API; component tests for the card states

**Notes:** Cross-feature blocker numbers are filled in once the speak-to-list and accounts-roles tickets are written.

## Comments
