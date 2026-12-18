# 06: Suspension and Platform Admin lists

Status: ready-for-agent
Labels: tier:stubbed, accounts-roles
Spec: `docs/specs/accounts-roles.md`
Decisions: D14, D91
Blocked by: 03

**What to build:** A Platform Admin sees Donors and Organizations by status and can mark one Verified or Suspended with a Reason. A suspended Donor can't list and sees why.

- [ ] `GET /admin/orgs?status=`, `GET /admin/donors?status=`, `POST /admin/{orgs|donors}/{id}/status { status, reason }`; each change in the Audit Log
- [ ] Suspended Donor: `POST /listings` → `403 SUSPENDED`; the app shows the Reason (criterion 10); running Jobs finish
- [ ] Admin list screen with filter and status action
- [ ] Integration and component tests

## Comments
