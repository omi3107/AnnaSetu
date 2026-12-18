# 04: Role switcher and first-time role details

Status: done
Labels: tier:built, accounts-roles
Spec: `docs/specs/accounts-roles.md`
Decisions: D76, D91
Blocked by: 02

**What to build:** A person with several roles switches between them from a header chip. A role already set up switches at once; the first time in a role, the app asks for that role's details, then switches.

- [x] Header chip always shows the active role; switcher lists held, invited and "Become a Donor"
- [x] Held + onboarded role switches without a form and reloads role data (criterion 6)
- [x] `POST /me/roles/{role}/{scopeId}/onboard` completes an INVITED role → ACTIVE (criterion 7, with volunteer details from 05)
- [x] App opens in the last used role on that device (`lastActiveRole`) (criterion 12)
- [x] Integration tests for onboard; component tests for the switcher

## Comments
- 2026-12-18: Done. Chip in both shells; "last used role" was already in `pickActiveRole` (02). Switching is instant (no loader needed). Scope shows as its id until Site/Org names load (site-ops). Site In-charge setup saves name/phone on the User.
