# 05: Volunteer simulator

Status: ready-for-agent
Labels: tier:built, jobs-tracking
Spec: `docs/specs/jobs-tracking.md`
Decisions: D39, D89
Blocked by: 04; accounts-roles 07

**What to build:** A demo-only simulator moves seeded Volunteers along real routes through the same positions API a phone uses, so the demo shows live tracking without people on the road.

- [ ] Lambda (demo stage only) signs in as seeded Volunteers, follows an Amazon Location route, posts positions to the same endpoint and checks (criterion 17)
- [ ] UI shows "Simulated" on simulated Jobs
- [ ] Can be started for a given Job from a script; stops at Hand-over
- [ ] Not deployed outside the demo stage (CDK condition + test)

## Comments
