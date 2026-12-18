# 05: Notification preferences

Status: ready-for-agent
Labels: tier:built, notifications
Spec: `docs/specs/notifications.md`
Decisions: D90
Blocked by: 03, 04

**What to build:** Each user can turn email and push on or off; action-needed alerts always show in the app.

- [ ] `PUT /me/notification-prefs { email, push }`; Notifier respects them (criterion 7)
- [ ] Settings screen with the two toggles and push permission state
- [ ] Integration and component tests

## Comments
