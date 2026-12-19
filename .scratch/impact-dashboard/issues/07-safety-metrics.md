# 07: Platform Admin safety metrics

Status: done
Labels: tier:built, impact-dashboard
Spec: `docs/specs/impact-dashboard.md`
Decisions: D51, D93
Blocked by: 02

**What to build:** The Platform Admin sees internal safety numbers: Verdict counts, Unsafe accepted, rejections and discards by Reason. Nobody else ever gets them.

- [x] `GET /admin/safety-metrics?period=`; non-admin → `403`, never returned elsewhere (criterion 10)
- [x] Safety metrics screen with charts and text alternatives
- [x] Integration and component tests

## Comments
- Counts only; "who and why" for each Unsafe accept stays in the Audit Log (DecisionMade, Platform Admin notified per D61) — no per-accept list on this screen yet.
