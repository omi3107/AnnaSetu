# 04: Web Push

Status: ready-for-human
Labels: tier:built, notifications
Spec: `docs/specs/notifications.md`
Decisions: D90
Blocked by: 02

**What to build:** Action-needed alerts show as phone notifications even when the app is closed (Android Chrome; iPhone when installed to the home screen).

- [ ] VAPID key pair in Secrets Manager; push adapter uses `pywebpush` (approved)
- [x] `POST /me/push-subscriptions`, `DELETE /me/push-subscriptions/{id}`; sign-out deletes this device's subscription (criterion 9)
- [x] 404/410 from a push endpoint deletes that subscription; other devices still get push (criterion 8)
- [x] Payload holds only type, short text and deep link; no address or personal data
- [x] Service worker shows the notification; the app asks permission at a useful moment (first Availability on, or first Offer inbox visit), never on first load
- [x] Integration tests with a fake push endpoint; component tests for the permission prompt

**Notes:** Unverified: Web Push on iOS needs the PWA installed.

## Comments

- Built: `VapidKeys` secret (CDK), `VapidPushSender` adapter (lazy `pywebpush`), `PushChannel`, subscription routes, `push-sw.js`, `PushPrompt` (Offer inbox + Availability on), sign-out deletes the device subscription. Tests: `test_notification_push.py` (11), `PushPrompt.test.tsx` (8).
- Left (needs the user): `pywebpush` is not installed in `backend` (add with `uv add pywebpush`); until then push is logged off and in-app/email still work. Generate a VAPID key pair, store `{"publicKey","privateKey","subject"}` in the `VapidKeys` secret after deploy, and set `VITE_VAPID_PUBLIC_KEY` in Amplify. First box stays open until then.
- Unverified: real delivery on Android Chrome and iOS (installed PWA).
