# 06: Suspension and Platform Admin lists

Status: done
Labels: tier:stubbed, accounts-roles
Spec: `docs/specs/accounts-roles.md`
Decisions: D14, D91
Blocked by: 03

**What to build:** A Platform Admin sees Donors and Organizations by status and can mark one Verified or Suspended with a Reason. A suspended Donor can't list and sees why.

- [x] `GET /admin/orgs?status=`, `GET /admin/donors?status=`, `POST /admin/{orgs|donors}/{id}/status { status, reason }`; each change in the Audit Log
- [x] Suspended Donor: `POST /listings` → `403 SUSPENDED`; the app shows the Reason (criterion 10); running Jobs finish
- [x] Admin list screen with filter and status action
- [x] Integration and component tests

## Comments
- 2026-12-18: Done (D98). Admin screen at `/admin` (no nav link yet). `GET /me` roles carry `suspended` + `statusReason`; a banner shows them. Org suspension is stored and checked via `org_status` once org-scoped actions (accept, Claim) are built in their specs.
