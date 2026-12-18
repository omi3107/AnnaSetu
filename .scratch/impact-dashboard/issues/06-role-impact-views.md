# 06: Role impact views

Status: ready-for-agent
Labels: tier:built, impact-dashboard
Spec: `docs/specs/impact-dashboard.md`
Decisions: D27, D50, D52
Blocked by: 02; accounts-roles 02

**What to build:** Donors, Org Admins, Site In-charges and Volunteers each see their own impact numbers after signing in.

- [ ] `GET /impact/me` returns only the active role's scope (criterion 9)
- [ ] Impact screen per role with all spec states
- [ ] Integration and component tests

## Comments
