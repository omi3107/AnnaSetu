# 05: Volunteer simulator

Status: ready-for-agent
Labels: tier:built, jobs-tracking
Spec: `docs/specs/jobs-tracking.md`
Decisions: D39, D89
Blocked by: 04; accounts-roles 07

**What to build:** A demo-only simulator moves seeded Volunteers along real routes through the same positions API a phone uses, so the demo shows live tracking without people on the road.

- [ ] Lambda (demo stage only) signs in as seeded Volunteers, follows an Amazon Location route, posts positions to the same endpoint and checks (criterion 17)
- [x] UI shows "Simulated" on simulated Jobs
- [x] Can be started for a given Job from a script; stops at Hand-over
- [ ] Not deployed outside the demo stage (CDK condition + test)

## Comments

Partly done (blocker accounts-roles 07 real sign-in not done):
- Built: `annasetu.simulator` (route walk, Start trip, `simulated: true` positions through `POST /jobs/{id}/positions` with the same checks, waits for pickup, walks the delivery leg, stops at Hand-over), Amazon Location road geometry (`LocationRoute`, Routes v2 `Simple` geometry) or straight line, `scripts/simulate_job.py` (deployed API with an ID token, or in-process). Tests: in-process run + refusals.
- Left: the Lambda + CDK demo-stage condition. Seeded Volunteers sign in by email code (D91), which a Lambda cannot read: needs a decision (e.g. Cognito admin auth for simulator users only, secret in Secrets Manager). Until then the script runs with a token from a real demo sign-in.
