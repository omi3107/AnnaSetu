# 06: Deep links with role switch

Status: done
Labels: tier:built, notifications
Spec: `docs/specs/notifications.md`
Decisions: D76, D90
Blocked by: 02; accounts-roles 04

**What to build:** Tapping a notification opens the right screen with the right role active, switching role if the user holds it.

- [x] Deep links include role and scope (`?role=SITE_INCHARGE:<siteId>`)
- [x] Held role → switch and open the screen; role not held → safe fallback screen with a message (criterion 12)
- [x] Works from inbox, email and push
- [x] Component tests for each case

## Comments

- Built: Notifier deep links carry `?role=` (domain `deep_link`, ticket 01). `RequireAuth` switches to a held role (ACTIVE/SUSPENDED), strips `role` and opens the screen; a role not held (or invited, or malformed) shows a safe message with a link home. Signed-out taps (email/push) keep the link through sign-in. Inbox, toast, email and push all open the same URL, so one path covers them. Tests: `RequireAuth.test.tsx` (7), `SignInPage.test.tsx` (+1).
- Unverified on a real phone: push `notificationclick` focusing an open tab (`push-sw.js`).
