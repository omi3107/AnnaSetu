# 06: Role impact views

Status: done
Labels: tier:built, impact-dashboard
Spec: `docs/specs/impact-dashboard.md`
Decisions: D27, D50, D52
Blocked by: 02; accounts-roles 02

**What to build:** Donors, Org Admins, Site In-charges and Volunteers each see their own impact numbers after signing in.

- [x] `GET /impact/me` returns only the active role's scope (criterion 9)
- [x] Impact screen per role with all spec states
- [x] Integration and component tests

## Comments
- Screen at `/impact/me` (nav "My impact"); small weekly summary on Org overview (closes the site-ops 05 gap) and Site home. Volunteer sees it via My impact (no Volunteer home summary card). Stats add a `VOL#<userId>` scope (D108).
