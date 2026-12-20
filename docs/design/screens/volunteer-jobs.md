# Screen: Volunteer Jobs (home, open Shares, Claim)

| | |
|---|---|
| Route | `/jobs` (Volunteer active) |
| Who | Volunteer (Arjun, scooter, evenings) |
| Tier | Built |
| Spec / decisions | [jobs-tracking §Volunteer home](../../specs/jobs-tracking.md) · D20, D24, D25, D27, D88, D103 |

## Purpose
Delivery-app feed of open Shares near me; Claim Plates in two taps.

## Mobile layout
```
┌──────────────────────────────┐
│ ◉ Jobs        [Volunteer ▾]🔔│
│ ┌──────────────────────────┐ │  Availability card
│ │ You're available  [●──]  │ │  switch, label says state
│ │ Helping Hands · Shahdara │ │
│ └──────────────────────────┘ │
│ My Job                       │  if one is active (pinned)
│ ┌──────────────────────────┐ │
│ │ Pickup at 11:15 pm  ›    │ │  → Job screen
│ └──────────────────────────┘ │
│ Open near you                │
│ ┌──────────────────────────┐ │  Share card
│ │ Laxmi Nagar → Shahdara   │ │  pickup area → Site area
│ │ 150 Plates left · 4.1 km │ │
│ │ ✓ Safe · ◔ 2:40          │ │
│ │              [ Claim ]   │ │
│ └──────────────────────────┘ │
├──────────────────────────────┤
│ 🛵 Jobs   ★ My impact  🔔  ☺ │
└──────────────────────────────┘
 Claim sheet:
│ Claim Plates                 │
│ [ − ]  40  [ + ]  of 150     │  prefilled from usual, min 10
│ Fits a scooter               │
│ [  Claim 40 Plates  ]        │
```
Exact addresses are not shown on cards (areas only) until the Claim (D27).

## Desktop
Untitled UI list with filters (distance) and a map card of pickup areas (area level).

## Components
Availability switch card, pinned active Job card, Share cards, Claim bottom sheet with stepper, empty states.

## States
| State | Shows |
|---|---|
| Loading | Card skeletons |
| Unavailable | Switch off; "Turn on to get Jobs" (feed hidden) |
| Available, none open | Illustration + "No Jobs near you now. We'll alert you." |
| Open Shares | Cards with Spoilage Clock |
| Training needed | Training screen before the first Claim ([role-setup](role-setup.md)) |
| Claiming | Stepper sheet (min 10, max unclaimed) |
| Claimed | Navigates to [Job screen](job-screen.md) |
| Taken | Snackbar "Someone took these Plates" + list refresh |
| Error | Retry |

## Copy
| EN | HI note |
|---|---|
| You're available · Turn on to get Jobs | "आप उपलब्ध हैं · काम पाने के लिए चालू करें" |
| Open near you · {n} Plates left | "आपके पास खुले · {n} प्लेट बाकी" |
| Claim {n} Plates | "{n} प्लेट लें" |
| Someone took these Plates | "ये प्लेट किसी और ने ले लीं" |
