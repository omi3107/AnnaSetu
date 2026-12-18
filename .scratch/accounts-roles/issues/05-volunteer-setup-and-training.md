# 05: Volunteer setup and training stub

Status: ready-for-agent
Labels: tier:stubbed, accounts-roles
Spec: `docs/specs/accounts-roles.md`
Decisions: D20, D88, D91
Blocked by: 04

**What to build:** An invited Volunteer sets their vehicle and usual Plates they can carry, reads one screen of hygiene rules, and can turn Availability on and off.

- [ ] `PATCH /volunteers/me { available, vehicle, capacityPlates }` (usual Plates > 0; used to prefill Claims)
- [ ] Training screen + `POST /volunteers/me/training-complete`; a Volunteer without it can't Claim (gate checked in jobs-tracking)
- [ ] Volunteer setup runs inside first-time onboarding (criterion 7)
- [ ] Integration and component tests

## Comments
