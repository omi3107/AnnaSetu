# 04: Role switcher and first-time role details

Status: ready-for-agent
Labels: tier:built, accounts-roles
Spec: `docs/specs/accounts-roles.md`
Decisions: D76, D91
Blocked by: 02

**What to build:** A person with several roles switches between them from a header chip. A role already set up switches at once; the first time in a role, the app asks for that role's details, then switches.

- [ ] Header chip always shows the active role; switcher lists held, invited and "Become a Donor"
- [ ] Held + onboarded role switches without a form and reloads role data (criterion 6)
- [ ] `POST /me/roles/{role}/{scopeId}/onboard` completes an INVITED role → ACTIVE (criterion 7, with volunteer details from 05)
- [ ] App opens in the last used role on that device (`lastActiveRole`) (criterion 12)
- [ ] Integration tests for onboard; component tests for the switcher

## Comments
