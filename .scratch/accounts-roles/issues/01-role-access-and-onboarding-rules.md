# 01: Role access and onboarding rules

Status: ready-for-agent
Labels: tier:built, accounts-roles
Spec: `docs/specs/accounts-roles.md`
Decisions: D13, D15, D27, D70, D76, D91
Blocked by: foundation 01

**What to build:** The pure rules every handler uses to decide who may do what: one permissions table, active-role resolution, role onboarding validators, the FSSAI format check and suspension rules.

- [ ] `can(active_role, action, resource)` covers every row of the permissions table in `docs/personas.md` §3 (criterion 9)
- [ ] `resolve_active_role` returns the membership or `ROLE_NOT_HELD` (criterion 8)
- [ ] Onboarding validators for Donor, Volunteer and Site In-charge; Donor Types and terms version come from config (criterion 5)
- [ ] `fssai_format_ok`: 14 digits, first digit 1 or 2 (criterion 4)
- [ ] Suspension rules: a suspended Donor or Organization can't start new actions; running Jobs may finish
- [ ] All written test-first, table-driven

## Comments
