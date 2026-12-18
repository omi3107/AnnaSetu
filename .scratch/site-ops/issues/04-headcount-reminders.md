# 04: Headcount reminders

Status: ready-for-agent
Labels: tier:built, site-ops
Spec: `docs/specs/site-ops.md`
Decisions: D90, D92
Blocked by: 02; notifications 02

**What to build:** Two hours before each Meal Service, a Site In-charge who hasn't entered Headcount gets one in-app reminder.

- [ ] Daily job creates one-time schedules 2 h before each Site's Meal Services
- [ ] Reminder checks Headcount first; sends one in-app notification only if missing (criterion 7)
- [ ] Integration tests with a fake Scheduler

## Comments
