# 05: Notification preferences

Status: done
Labels: tier:built, notifications
Spec: `docs/specs/notifications.md`
Decisions: D90
Blocked by: 03, 04

**What to build:** Each user can turn email and push on or off; action-needed alerts always show in the app.

- [x] `PUT /me/notification-prefs { email, push }`; Notifier respects them (criterion 7)
- [x] Settings screen with the two toggles and push permission state
- [x] Integration and component tests

## Comments

- Built: `PUT /me/notification-prefs` (validated, audited without personal data), Account page settings (email/push toggles, push not granted/blocked/unsupported, email-confirm hint). Notifier skips a channel the user turned off (tests in `test_notification_email.py`, `test_notification_push.py`). Tests: `test_me_handler.py` (+4), `NotificationSettings.test.tsx` (7).
- Note: "Email unconfirmed" shows as a hint while email is on; the app doesn't read the SNS subscription state (demo).
