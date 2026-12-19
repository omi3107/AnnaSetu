# Handoff 2026-12-19: notifications 01–06 + live screen updates

## Status
- Done on `main` (not pushed): notifications 01, 02, 03, 05, 06. 04 is built but `ready-for-human` (needs `pywebpush` + VAPID keys). jobs-tracking 10: WebSocket box ticked (site-ops 05 embed still open).
- Decisions: D105 (notifications build details, incl. email, Web Push, prefs, deep links), D106 (ids-only live screen updates). No new ADR.
- Checks: backend 1186 tests, infra 69, frontend 243 pass; ruff check + format clean (backend); `cdk synth --quiet` and `npm run build` pass. Infra ruff has 3 E501s in `test_jobs_infra.py` / `test_matching_infra.py` from earlier sessions (left alone).

## What was added
- Domain: `domain/notifications.py` (recipients table, current holder, close rules, deep links with `?role=`), `domain/notification_templates.py` + `config/notification_templates_v1.json` (en/hi email/push text, ASCII SNS subject fallback).
- Data: GSI8 `MEMBERS#<role>[#scope]` on memberships (role-holder lookup) and `CLOSE#<key>` on open notifications. `NotificationStore` (put-once via dedupe marker, close, inbox, push subscriptions).
- Notifier Lambda (`handlers/events/notifier.py`, idempotent): close first, then put + WebSocket `notification.new`, then email/push for action-needed when prefs allow.
- Email: `SqsEmailOutbox` → `handlers/queue/email_sender.py` → one SNS topic with `userId` filter policy; DLQ after 3 receives + alarm.
- Web Push: `adapters/web_push.py` (lazy `pywebpush`), `PushChannel` (404/410 deletes subscription), `POST/DELETE /me/push-subscriptions`, `VapidKeys` secret, `public/push-sw.js`, `PushPrompt` (Offer inbox, Availability on), sign-out forgets the device.
- REST: `GET /notifications`, `POST /notifications/{id}/read`, `POST /notifications/read-all`, `PUT /me/notification-prefs`.
- Frontend: inbox page, bell, toast (`features/notifications`), settings on the Account page, `RequireAuth` deep-link role switch, sign-in returns to the requested path.
- Live updates: `handlers/events/live_updates.py` pushes `listing.changed` / `job.changed` (ids only) on every Listing/Job event; Jobs API pushes the same per position. Screens now on `useLiveResource` (5 s poll fallback): Donor progress + tracking, Offer inbox, Volunteer home, Site tracking, Org jobs map (watches each Job; 30 s new-Job sweep while live).

## Needs the user's OK / action
- Install `pywebpush` in `backend` (`uv add pywebpush`); not installed, push is logged off until then.
- After deploy: generate a VAPID key pair, put `{publicKey, privateKey, subject}` in the `VapidKeys` secret, set `VITE_VAPID_PUBLIC_KEY` for the frontend; subscribe each demo user's email to the SNS topic (`SnsEmailSender.subscribe`) and confirm.
- Push to GitHub; deploy (new: Notifier, LiveUpdates, EmailSender Lambdas, SQS + DLQ, SNS topic, alarm, secret).

## Known gaps / risks
- Real delivery unverified: Web Push on Android/iOS (installed PWA), SNS email, `notificationclick` focusing an open tab.
- "Email unconfirmed" setting state is a static hint; SNS subscription state isn't read.
- Headcount reminder (D92) has no event yet; no notification row until site-ops adds it.
- The finer-grained WebSocket types in `docs/api.md` §14 (`offer.new`, `job.position`, …) stay Designed; screens refetch on the ids-only pushes.

## Next
1. User: `pywebpush` + VAPID → close notifications 04.
2. site-ops 02 → 04 (headcount reminders use the Notifier) and 05 (embed `OrgJobsMap`), site-ops 03, impact-dashboard 01.
3. jobs-tracking 05 still waits on the simulator sign-in decision.
