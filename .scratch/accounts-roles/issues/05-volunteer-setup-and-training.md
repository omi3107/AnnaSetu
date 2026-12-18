# 05: Volunteer setup and training stub

Status: done
Labels: tier:stubbed, accounts-roles
Spec: `docs/specs/accounts-roles.md`
Decisions: D20, D88, D91
Blocked by: 04

**What to build:** An invited Volunteer sets their vehicle and usual Plates they can carry, reads one screen of hygiene rules, and can turn Availability on and off.

- [x] `PATCH /volunteers/me { available, vehicle, capacityPlates }` (usual Plates > 0; used to prefill Claims)
- [x] Training screen + `POST /volunteers/me/training-complete`; a Volunteer without it can't Claim (gate checked in jobs-tracking)
- [x] Volunteer setup runs inside first-time onboarding (criterion 7)
- [x] Integration and component tests

## Comments
- 2026-12-18: Done. Availability toggle on the account page for the Volunteer role; sparse GSI5 kept in step. The "no Claim without training" check itself belongs to jobs-tracking (reads `trainingCompletedAt`). Training can also be finished during onboarding.
