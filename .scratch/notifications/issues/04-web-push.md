# 04: Web Push

Status: ready-for-agent
Labels: tier:built, notifications
Spec: `docs/specs/notifications.md`
Decisions: D90
Blocked by: 02

**What to build:** Action-needed alerts show as phone notifications even when the app is closed (Android Chrome; iPhone when installed to the home screen).

- [ ] VAPID key pair in Secrets Manager; push adapter uses `pywebpush` (approved)
- [ ] `POST /me/push-subscriptions`, `DELETE /me/push-subscriptions/{id}`; sign-out deletes this device's subscription (criterion 9)
- [ ] 404/410 from a push endpoint deletes that subscription; other devices still get push (criterion 8)
- [ ] Payload holds only type, short text and deep link; no address or personal data
- [ ] Service worker shows the notification; the app asks permission at a useful moment (first Availability on, or first Offer inbox visit), never on first load
- [ ] Integration tests with a fake push endpoint; component tests for the permission prompt

**Notes:** Unverified: Web Push on iOS needs the PWA installed.

## Comments
