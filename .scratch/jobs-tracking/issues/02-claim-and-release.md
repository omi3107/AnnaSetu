# 02: Open Shares, Claim and release

Status: ready-for-agent
Labels: tier:built, jobs-tracking
Spec: `docs/specs/jobs-tracking.md`
Decisions: D20, D27, D88
Blocked by: 01; matching-offers 04; accounts-roles 05

**What to build:** A Volunteer sees accepted Shares of their Organization that still need carrying, Claims the Plates they can carry (prefilled from their profile), and can drop out, which frees those Plates for someone else.

- [ ] `GET /orgs/{orgId}/open-shares`; open Shares list UI with the Claim sheet
- [ ] `POST /shares/{id}/claim { plates }`: conditional write on `platesUnclaimed` + Job created as Assigned in one transaction (criteria 2, 3); race → `409 PLATES_ALREADY_CLAIMED` (criterion 4)
- [ ] No training → `403` and the training screen shows (criterion 5)
- [ ] `POST /jobs/{id}/release { reason }`: Job Cancelled, Plates return to unclaimed (criterion 6)
- [ ] Sensitive Site exact address never in open Shares; included in `GET /jobs/{id}` after Claim (criterion 7)
- [ ] Every transition writes an Audit entry and publishes its event so everyone on the Listing is notified (criterion 18)
- [ ] Integration tests incl. the race; component tests

## Comments
