# 06: No Site left: Donor chooses

Status: done
Labels: tier:built, matching-offers
Spec: `docs/specs/matching-offers.md`
Decisions: D10, D23, D87
Blocked by: 05

**What to build:** When no reachable Site is left, the Donor is told and chooses to keep trying (one more round, wider radius, Caution Sites included) or discard the remaining Plates with a Reason.

- [x] Empty replan → `MatchingExhausted` event + `matching.exhausted` to the Donor
- [x] `POST /listings/{id}/remainder { action: KEEP_TRYING | DISCARD, reason }`; Discard needs a Reason and adds to `discardedPlates` (criterion 13)
- [x] Keep trying excludes Sites that already said no; repeats each time a round ends empty
- [x] Donor sheet UI for the choice; integration and component tests

## Comments
- `MatchingExhausted` is emitted and `listing.matching.status = EXHAUSTED`; the `matching.exhausted` push is the Notifier's job (notifications spec). The Donor progress screen (ticket 07) polls and shows the sheet.
- Keep trying = one more round with no radius limit (arrival must still be before Safe-until), Caution Sites in, Sites that said no out.
- Discard of everything left with no live Share closes the Listing and cancels its Spoilage Clock alerts.
