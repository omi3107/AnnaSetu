# 02: Notifier and in-app inbox

Status: ready-for-agent
Labels: tier:built, notifications
Spec: `docs/specs/notifications.md`
Decisions: D34, D61, D84, D90
Blocked by: 01; foundation 04, 05; accounts-roles 02

**What to build:** Every user has an inbox that fills live: the Notifier turns domain events into one notification per recipient, closes them when someone acts, and pushes them over WebSocket (or polling).

- [ ] Notifier Lambda on the bus: dedupe key `<type>#<entityId>#<userId>` with conditional put; idempotent on event id (criterion 2)
- [ ] Close-on-act sets `closedAt` and pushes `notification.closed` (criterion 3)
- [ ] `GET /notifications`, `POST /notifications/{id}/read`, `POST /notifications/read-all`; notifications expire after 30 days
- [ ] No text or payload has a Sensitive Site's exact address before the recipient may see it (criterion 10)
- [ ] Inbox + toast UI with all spec states; action-needed alerts use sound/vibration when the app is open; polling within 5 s when the socket is down (criterion 14)
- [ ] Integration tests (duplicate events, close-on-act); component tests

## Comments
