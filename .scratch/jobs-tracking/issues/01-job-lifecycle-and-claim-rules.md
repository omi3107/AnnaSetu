# 01: Job lifecycle and Claim rules

Status: ready-for-agent
Labels: tier:built, jobs-tracking
Spec: `docs/specs/jobs-tracking.md`
Decisions: D75, D88, D89
Blocked by: foundation 01; matching-offers 02

**What to build:** The pure rules for Jobs: allowed Job transitions, how a Share's progress is summed from its Jobs, and whether a Claim amount is valid.

- [ ] Job transitions per D75/D88; invalid → `INVALID_TRANSITION`; terminal states never reopen
- [ ] `share_progress(share, jobs)` → claimed / picked up / delivered Plates and whether the Share is Completed
- [ ] `claim`: min 10 unless fewer left, ≤ unclaimed (criterion 3)
- [ ] All written test-first, table-driven

## Comments
