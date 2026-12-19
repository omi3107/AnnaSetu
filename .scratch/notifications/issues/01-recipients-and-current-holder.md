# 01: Recipients table and current holder

Status: done
Labels: tier:built, notifications
Spec: `docs/specs/notifications.md`
Decisions: D6, D27, D61, D88, D90, D92
Blocked by: foundation 01

**What to build:** One pure module decides who hears about each event, on which channels, and when it closes: the recipients table from the spec plus the rule for who currently holds the food.

- [x] `recipients(event, listing_context)` implements every row of the spec's recipients table; no other module decides recipients
- [x] Current holder: Donor until pickup, Volunteer in transit (per Job), Site In-charge after Hand-over
- [x] Action-needed flags and `closesOn` per row (e.g. `ShareAccepted` closes `OFFER_NEW` and `OFFER_REMINDER`)
- [x] Criteria 1, 4, 5 and 6 pass at the domain level
- [x] All written test-first, table-driven

## Comments
