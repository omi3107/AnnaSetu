# 01: Role access and onboarding rules

Status: done
Labels: tier:built, accounts-roles
Spec: `docs/specs/accounts-roles.md`
Decisions: D13, D15, D27, D70, D76, D91
Blocked by: foundation 01

**What to build:** The pure rules every handler uses to decide who may do what: one permissions table, active-role resolution, role onboarding validators, the FSSAI format check and suspension rules.

- [x] `can(active_role, action, resource)` covers every row of the permissions table in `docs/personas.md` §3 (criterion 9)
- [x] `resolve_active_role` returns the membership or `ROLE_NOT_HELD` (criterion 8)
- [x] Onboarding validators for Donor, Volunteer and Site In-charge; Donor Types and terms version come from config (criterion 5)
- [x] `fssai_format_ok`: 14 digits, first digit 1 or 2 (criterion 4)
- [x] Suspension rules: a suspended Donor or Organization can't start new actions; running Jobs may finish
- [x] All written test-first, table-driven

## Comments

Done 2026-12-18: `domain/permissions.py` (`can`, `resolve_active_role`, `suspension_check`), `domain/onboarding.py`, config `donor_types.json`, `terms.json`, `vehicles.json`. "When Available" for Accept Job is left to jobs-tracking claim rules (needs the VolunteerProfile). Build details in D95.
