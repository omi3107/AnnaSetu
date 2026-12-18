# 07: Platform Admin safety metrics

Status: ready-for-agent
Labels: tier:built, impact-dashboard
Spec: `docs/specs/impact-dashboard.md`
Decisions: D51, D93
Blocked by: 02

**What to build:** The Platform Admin sees internal safety numbers: Verdict counts, Unsafe accepted, rejections and discards by Reason. Nobody else ever gets them.

- [ ] `GET /admin/safety-metrics?period=`; non-admin → `403`, never returned elsewhere (criterion 10)
- [ ] Safety metrics screen with charts and text alternatives
- [ ] Integration and component tests

## Comments
