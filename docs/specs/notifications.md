# Spec: Notifications

Status: ready-for-agent
Labels: tier:built, notifications
Decisions: D6, D10, D27, D34, D35, D61, D75, D81, D84, D87, D88, D89, D90
Related docs: `docs/personas.md` §4 · `docs/architecture.md` §4.6a, §4.7 · `docs/api.md` §10, WebSocket · `docs/data-model.md` (Notification) · other specs' event lists

## Problem Statement

Food rescue is a race against the Spoilage Clock across four people who never see each other. A Site In-charge has a few minutes to answer an Offer, a Volunteer must notice that Plates need carrying, the current holder must know when time is running out, and everyone must know when someone accepts or rejects food (D61). If alerts are missed, food times out; if there are too many, people stop reading them. The app is a PWA, so alerts must reach people even when the app isn't open.

## Solution

One **Notifier** listens to domain events (D84) and decides who must hear about each one, using one recipients table. Every notification lands in the in-app **inbox** and is pushed live over WebSocket. **Action-needed alerts** (someone must do something now) also go by **email** and **Web Push**, so they reach a locked phone. Each person gets each alert once, alerts close when someone acts, and each user can turn email and push on or off. Text is in the user's language.

## Tier

| Part | Tier |
|---|---|
| Notifier on the event bus, recipients table, dedupe, close-on-act | Built |
| In-app inbox + WebSocket push + 5 s polling fallback | Built |
| Email via SNS (adapter; SES later) | Built (SNS) / Designed (SES, D81) |
| Web Push for action-needed alerts | Built (D90) |
| Email on/off, push on/off | Built |
| SMS (DLT), WhatsApp, quiet hours, per-event settings, digest emails | Designed |

## Personas

All roles receive notifications: **Donor**, **Site In-charge**, **Volunteer**, **Org Admin**, **Platform Admin**. Public viewers receive none.

## User Stories

1. As any user, I want an inbox of my notifications for my active role, so that I can catch up on what happened.
2. As any user, I want new notifications to appear live without refreshing, so that I see them at once.
3. As any user on a bad connection, I want notifications to keep arriving by polling, so that a dropped socket doesn't hide them.
4. As a Site In-charge, I want a phone notification for a new Offer even with my screen locked, so that I can answer within the Reply Window.
5. As a Site In-charge, I want an email too, so that a shared Site phone or a laptop also gets it.
6. As a Site In-charge, I want a reminder halfway through the Reply Window, so that I don't lose the food.
7. As an Available Volunteer, I want a phone notification when a Share near me needs carrying, so that I can Claim it.
8. As an Available Volunteer, I want only one push and email per Share (re-alerts in-app only), so that I'm not spammed.
9. As the current holder, I want a phone notification at 15 minutes left and when time has passed, so that I decide in time.
10. As anyone on a Listing, I want the 50 % clock alert in-app, so that I'm aware without being disturbed.
11. As anyone on a Listing, I want to be told of every accept or reject Decision with its Reason, so that nobody is surprised (D61).
12. As a Platform Admin, I want an email and push when Unsafe or Expired food is accepted, so that I can follow up.
13. As a Donor, I want a phone notification when no Site is left, so that I can choose Keep trying or Discard quickly.
14. As a Donor, I want in-app updates when Sites accept, Volunteers Claim, pickup and delivery happen, so that I can follow my food.
15. As a Site In-charge, I want a phone notification when a Volunteer has handed over food and I haven't confirmed, so that they aren't kept waiting.
16. As an Org Admin, I want to be alerted when Split Proof couldn't be taken, so that I can check fairness.
17. As anyone, I want an alert to disappear from my "needs action" list once someone has acted, so that I don't act twice.
18. As anyone, I want each alert only once, even if the system retries, so that I trust the alerts.
19. As anyone, I want to tap a notification and land on the right screen with the right role active, so that I can act immediately.
20. As anyone, I want notifications in Hindi or English, following my app language, so that I understand them.
21. As anyone, I want to turn email and push on or off, so that I control how I'm reached.
22. As a user who denied push permission, I want a gentle explanation and a way to retry, so that I can change my mind.
23. As a user, I want push to work on each device I've signed in on, and stop when I sign out, so that alerts follow me but not my old phone.
24. As a Sensitive Site's In-charge, I want notifications to never include the exact address to anyone not yet allowed (D27), so that locations stay protected.
25. As the team, I want failed sends retried and then parked in a dead-letter queue with an alarm, so that nothing fails silently.

## Implementation Decisions

### Modules
- **Recipients domain module** (pure): `recipients(event, listing_context) → [{userId, role, scopeId, actionNeeded, closesOn}]`. One table (below) is the single source; no other module decides recipients.
- **Current holder** (pure): Donor until pickup, Volunteer in transit (per Job), Site In-charge after Hand-over (D6).
- **Notifier** (Lambda on the event bus): for each recipient → build `dedupeKey = <type>#<entityId>#<userId>` → conditional put (skip if exists) → push `notification.new` over WebSocket → if action-needed and user prefs allow: email adapter and push adapter. Idempotent on `eventId` (D84).
- **Close-on-act**: when an event in `closesOn` arrives (e.g. `ShareAccepted` closes `OFFER_NEW` and `OFFER_REMINDER` for that Share), the Notifier sets `closedAt` and pushes `notification.closed`.
- **Email adapter**: SNS for the demo (each seeded user confirms a subscription first), SES later (D81). Plain, short, localised template with one deep link.
- **Push adapter**: Web Push with VAPID via `pywebpush`. Expired subscriptions (HTTP 404/410) are deleted. Payload holds only type, short text and a deep link; no address or personal data.
- **Templates**: i18n keys per notification type with params; rendered by the server for email/push in the user's language, and by the PWA for the inbox.

### Recipients table (v1)
| Event → notification | Donor | Site In-charge | Volunteer | Org Admin | Platform Admin | Action-needed |
|---|---|---|---|---|---|---|
| `ShareOffered` → `OFFER_NEW` | — | ✓ that Site | — | — | — | ✓ |
| Reply Window half → `OFFER_REMINDER` | — | ✓ | — | — | — | ✓ |
| `ShareAccepted` / `ShareRejected` / `ShareTimedOut` / `ShareCancelled` | ✓ | ✓ | ✓ (Claimed) | ✓ | — | — |
| `MatchingExhausted` | ✓ | — | — | — | — | ✓ |
| `ShareAccepted` → `SHARE_NEEDS_VOLUNTEERS` (first) | — | — | ✓ Available, Site's Org | — | — | ✓ |
| Volunteer re-alert | — | — | ✓ Available, Site's Org | — | — | in-app only |
| `JobAssigned` (Claim) / `JobReleased` | ✓ | ✓ | — | ✓ | — | — |
| `DecisionMade` (any accept / reject) | ✓ | ✓ | ✓ (on the Listing) | ✓ | — | — |
| `DecisionMade` accepting Unsafe or Expired | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ (Platform Admin only) |
| `ClockAlert` 50 % | ✓ | ✓ | ✓ | — | — | — |
| `ClockAlert` 15 min / passed | ✓ | ✓ | ✓ | — | — | ✓ (current holder only) |
| `SafeUntilShortened` | ✓ | ✓ | ✓ | — | — | — |
| Arrival Caution | ✓ | ✓ | ✓ | — | — | — |
| `JobPickedUp` / `JobRejectedAtPickup` | ✓ | ✓ | ✓ other Jobs (check carefully on reject) | ✓ | — | — |
| `SplitProofUploaded` | ✓ | ✓ | ✓ later Jobs | ✓ | — | — |
| Split Proof camera failure | — | — | — | ✓ | — | ✓ |
| `JobHandedOver` | ✓ | ✓ | — | — | — | — |
| Hand-over not confirmed (+10 min) | — | ✓ | — | — | — | ✓ |
| `JobDelivered` | ✓ | — | ✓ | ✓ | — | — |
| Site Outcome reminders | — | ✓ | — | — | — | in-app only |
| Headcount reminder 2 h before each Meal Service (D92) | — | ✓ | — | — | — | in-app only |

"On the Listing" = the Donor, the Site In-charges of its Shares, the Volunteers with Jobs on it, and those Sites' Org Admins. A Site In-charge or Volunteer only hears about their own Share or Job unless the row says otherwise.

### API
- `GET /notifications?unread=true&actionNeeded=true`, `POST /notifications/{id}/read` (as `docs/api.md` §10).
- `POST /notifications/read-all` (added).
- `PUT /me/notification-prefs { email: bool, push: bool }` (added).
- `POST /me/push-subscriptions { endpoint, keys }`, `DELETE /me/push-subscriptions/{id}` (added; delete on sign-out).
- WebSocket: `notification.new`, `notification.closed`.

### Data (in `docs/data-model.md`)
- Notification: add `actionNeeded`, `closesOn`, `deepLink`, `channelsSent {inApp, email, push}`.
- User: `notificationPrefs {email, push}`, `language`.
- PushSubscription: `{userId, subscriptionId, endpoint, keys, userAgent, createdAt}`.
- Notifications expire after 30 days (TTL).

### Interactions
- Deep links include the role and scope (`?role=SITE_INCHARGE:<siteId>`); the PWA switches role if the user holds it (D76).
- The PWA asks for push permission at a useful moment (first time turning on Availability, or first Offer inbox visit), never on first load.
- Urgent in-app alerts (action-needed) use sound/vibration when the app is open.

## UI screens and states

Visual design follows the design document when it arrives; this is the content and state outline.

### Inbox (bell)
| State | Shows |
|---|---|
| Empty | "No notifications" |
| Unread | Badge count; "Needs action" section first, then the rest by time |
| Closed | Action-needed item greyed: "Done by {who}" |
| Offline | Cached list + "last updated {time}" |
| Error | Retry |

### Toast / banner (app open)
| State | Shows |
|---|---|
| Info | Short text, tap to open |
| Action-needed | Prominent banner, sound/vibration, tap to open |

### Notification settings
| State | Shows |
|---|---|
| Default | Email on/off, push on/off |
| Push not granted | Explanation + "Allow notifications" |
| Push blocked | How to unblock in browser settings |
| Push unsupported | "Your browser can't show notifications; install the app or use email" |
| Email unconfirmed (demo) | "Confirm the email we sent you" |

## Acceptance Criteria

1. **Given** `ShareOffered`, **then** the Site In-charge gets an in-app notification, an email and a push (if enabled); nobody else does.
2. **Given** the same event delivered twice, **then** each recipient has exactly one notification.
3. **Given** `ShareAccepted`, **then** that Share's `OFFER_NEW` and `OFFER_REMINDER` are closed for the Site In-charge.
4. **Given** a Share needs Volunteers, **then** Available Volunteers of the Site's Org get one push and email; later re-alerts are in-app only; Unavailable Volunteers get none.
5. **Given** a 15-min clock alert while a Volunteer carries the food, **then** the Volunteer gets push and email, while the Donor and Site In-charge get in-app only.
6. **Given** a Decision accepting Expired food, **then** the Platform Admin gets in-app, email and push.
7. **Given** a user with email off, **then** no email is sent but in-app and push still work (if push on).
8. **Given** a push endpoint returns 410, **then** that subscription is deleted and the other devices still get push.
9. **Given** sign-out, **then** that device's push subscription is deleted.
10. **Given** a Sensitive Site, **then** no notification text or payload contains its exact address before the recipient may see it (D27).
11. **Given** a user with app language Hindi, **then** their email and push text is Hindi.
12. **Given** a tap on a notification for a role the user holds, **then** the PWA opens the right screen with that role active.
13. **Given** the email adapter fails 3 times, **then** the message goes to the dead-letter queue and an alarm fires; in-app delivery is unaffected.
14. **Given** the WebSocket is down, **then** the inbox updates within 5 s by polling.

## Testing Decisions

- Test behaviour at the seams, not internals.
- **Seam 1 — recipients domain (TDD, pytest):** one test per table row, plus current holder per Job state, Sensitive Site redaction, Unsafe/Expired escalation.
- **Seam 2 — Notifier integration (pytest, moto, fake email and push adapters, fake WebSocket poster):** dedupe on retry, close-on-act, prefs respected, 410 cleanup, DLQ on repeated failure.
- **Frontend:** inbox states, settings states, permission flows (mocked `Notification` and Push APIs), deep-link role switch.
- Prior art: earlier specs' table-driven domain tests.

## Out of Scope

- The events themselves and when they fire (other specs).
- SMS, WhatsApp, SES production email, quiet hours, per-event preferences, digests, Polly voice calls — Designed.
- Complaint notifications (D38) — Designed.

## Further Notes

- **To verify:** SNS email subscription confirmation flow for seeded users; Web Push on the team's Android test phones; iOS needs the PWA installed (16.4+).
- **Dependency:** `pywebpush` (user approved installing it, D90).
- **Risk:** SNS email is not meant for many individual recipients; fine for the demo, SES in production (D81).
- **Suggested ticket slices:** recipients table + current holder · Notifier (dedupe, close-on-act, in-app + WebSocket) · email adapter (SNS) · push adapter + subscriptions API + VAPID secret · prefs API · inbox + toast UI · settings + permission UI · deep links with role switch.
