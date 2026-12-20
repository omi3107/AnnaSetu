# Screen: Notifications (inbox, toast, settings)

| | |
|---|---|
| Route | `/notifications` (bell); toast overlays any screen; settings inside [Account](account.md) |
| Who | All signed-in roles |
| Tier | Built (web push needs VAPID setup, see handoff) |
| Spec / decisions | [notifications spec](../../specs/notifications.md) · D35, D61, D90, D105 |

## Purpose
One place for what needs action now, then everything else. Like a delivery app's order updates.

## Mobile layout
```
┌──────────────────────────────┐
│ Alerts                       │
│ Needs action (2)             │  section, primary tint
│ ┌──────────────────────────┐ │
│ │ 🔔 New Offer · 150 Plates │ │  unread dot, title-md
│ │ Reply in 8 min    [Open] │ │
│ └──────────────────────────┘ │
│ ┌──────────────────────────┐ │
│ │ ⚠ Record outcome         │ │
│ │ Shahdara 1 · Job #A3     │ │
│ └──────────────────────────┘ │
│ Earlier                      │
│ ✓ Arjun picked up 150 Plates │  2-line list items, time right
│   10:42 pm                   │
│ ◌ Offer accepted — Done by   │  closed item greyed
│   Sunita                     │
└──────────────────────────────┘
 Toast (any screen, top, under app bar):
│ 🔔 New Offer: 150 Plates  ›  │  info = snackbar 4 s
 Action-needed banner: tonal card, stays until opened or dismissed,
 sound/vibration once.
```

## Desktop
Bell opens an Untitled UI slide-out panel (400 px) with the same two sections; full page at `/notifications`.

## Components
List items with leading icon + unread dot, section headers, snackbar, banner, badge on bell and nav tab.

## States
| State | Shows |
|---|---|
| Empty | Illustration + "No notifications" |
| Unread | Badge count; "Needs action" first |
| Closed | Greyed item "Done by {who}" |
| Offline | Cached list + "Last updated {time}" |
| Error | Retry |
| Toast info | Short text, tap to open |
| Toast action-needed | Prominent banner + sound/vibration |
| Settings: default | Email on/off, push on/off |
| Push not granted | Explanation + "Allow notifications" |
| Push blocked | Steps to unblock in browser settings |
| Push unsupported | "Your browser can't show notifications; install the app or use email" |
| Email unconfirmed | "Confirm the email we sent you" |

## Copy
| EN | HI note |
|---|---|
| Alerts · Needs action · Earlier | "सूचनाएँ · कार्रवाई ज़रूरी · पहले की" |
| Done by {who} | "{who} ने कर दिया" |
| Allow notifications | "सूचनाएँ चालू करें" |
| No notifications | "कोई सूचना नहीं" |
