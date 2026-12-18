# 06: No Site left: Donor chooses

Status: ready-for-agent
Labels: tier:built, matching-offers
Spec: `docs/specs/matching-offers.md`
Decisions: D10, D23, D87
Blocked by: 05

**What to build:** When no reachable Site is left, the Donor is told and chooses to keep trying (one more round, wider radius, Caution Sites included) or discard the remaining Plates with a Reason.

- [ ] Empty replan → `MatchingExhausted` event + `matching.exhausted` to the Donor
- [ ] `POST /listings/{id}/remainder { action: KEEP_TRYING | DISCARD, reason }`; Discard needs a Reason and adds to `discardedPlates` (criterion 13)
- [ ] Keep trying excludes Sites that already said no; repeats each time a round ends empty
- [ ] Donor sheet UI for the choice; integration and component tests

## Comments
