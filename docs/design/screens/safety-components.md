# Shared: Verdict card, Decision sheet, Spoilage Clock

Used on Draft review, Listing detail, Offer detail, Job screen, Site delivery. Not a route.

| | |
|---|---|
| Who | Donor, Site In-charge, Volunteer (whoever decides that step) |
| Tier | Built |
| Spec / decisions | [food-safety §UI](../../specs/food-safety.md) · D5, D6, D10, D52, D85, D94 |

## Verdict card
```
┌──────────────────────────────┐
│ ⛔ Unsafe                     │  badge: icon + label + colour
│ Safe until 11:50 pm (passed) │  title-md, tabular
│ Set by Paneer                │
│ Reasons                      │
│ • Scrambled egg is on the    │  Discard List / Expired first
│   Discard List               │
│ • Kept at room temp > 2 h    │
│ Rules v1                     │  label-sm muted
└──────────────────────────────┘
```
| State | Shows |
|---|---|
| Loading | Skeleton (badge + 2 lines) |
| Safe | Green container, ✓ "Safe", Safe-until, "Set by {Dish}" |
| Caution | Amber container, ⚠ "Caution", Reasons, Safe-until |
| Unsafe | Red container, ⛔ "Unsafe", Reasons (Discard List / Expired first) |
| Expired | Red banner "Time limit passed" above the Verdict |
| Preview failed | "Couldn't check safety" + Retry |
| Shortened | Info note "Safe-until moved earlier at pickup: {old} → {new}" |

Compact form (on cards): badge + "until 1:30 am". Never a colour dot alone.

## Decision sheet (modal bottom sheet)
```
┌──────────────────────────────┐
│ ───                          │  drag handle
│ Accept this food?            │  title-lg
│ ⚠ Caution · until 1:30 am    │  compact Verdict
│ Reason (needed to reject)    │
│ [ choose a reason       ▾ ]  │  common reasons + "Other"
│ [ note (optional)        ]   │
│ [ I reject ]  [ I accept ]   │  outlined + filled, equal size
│ Everyone on this Listing     │  label-sm: who gets notified
│ will be told.                │
└──────────────────────────────┘
```
| State | Shows |
|---|---|
| Safe / Caution | "I accept" · "I reject" (Reason required for reject) |
| Unsafe / Expired | Warning text "This food is marked Unsafe. If you accept, say why."; "I accept" needs a Reason; both buttons stay enabled (D6: notify, never block) |
| Submitting | Buttons disabled, spinner in pressed button |
| Conflict (409) | "Someone already acted" + Refresh |
| Error | Message + Retry; inputs kept |
| Offline | "Connect to decide" (nothing queued) |

Desktop: Untitled UI modal (md, 480 px) with the same content.

## Spoilage Clock
```
 ◔ 2:40 left        (ring shows % of safe time left)
```
| State | Shows |
|---|---|
| Normal | Ring `primary`, "h:mm left" |
| ≤ 50 % | Ring + text amber (Caution colour) |
| ≤ 15 min | Red + "Serve or discard soon" |
| Expired | "Expired {n} min ago" (red) |
| Stopped | "Delivered at {time}" (neutral) |
| Stale | Small "Last synced {time}" when offline |

Sizes: small (card, 20 px ring), medium (sheet header, 40 px), large (Job/Site delivery, 64 px). Screen readers: announced only on threshold changes.

## Copy
| EN | HI note |
|---|---|
| Safe · Caution · Unsafe | "सुरक्षित · सावधानी · असुरक्षित" |
| Safe until {time} · Set by {Dish} | "{time} तक सुरक्षित · {Dish} के कारण" |
| Time limit passed | "समय सीमा निकल गई" |
| I accept · I reject | "स्वीकार करें · मना करें" (gender-neutral) |
| {h:mm} left · Serve or discard soon | "{h:mm} बाकी · जल्दी परोसें या फेंकें" |
| Someone already acted | "किसी और ने पहले ही फ़ैसला कर लिया" |
