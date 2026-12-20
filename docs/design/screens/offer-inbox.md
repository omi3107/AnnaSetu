# Screen: Offer inbox and Offer detail

| | |
|---|---|
| Route | `/offers` (detail as full-screen sheet over the inbox) |
| Who | Site In-charge (Sunita) |
| Tier | Built |
| Spec / decisions | [matching-offers §Site In-charge](../../specs/matching-offers.md) · [food-safety §Decision](../../specs/food-safety.md) · D10, D22, D74, D102 |

## Purpose
Decide an Offer in one screen inside the Reply Window (default 10 min).

## Mobile layout
```
┌──────────────────────────────┐
│ ◉ Offers         [Site ▾] 🔔 │
│ [ New (1) | Accepted ]       │  tabs
│ ┌──────────────────────────┐ │  Offer card (highlighted when new)
│ │ 150 Plates · Veg         │ │
│ │ Dal makhani, jeera rice, │ │
│ │ paneer, kheer            │ │
│ │ ✓ Safe · ◔ 2:40 left     │ │
│ │ Reply in ▓▓▓▓▓░░ 7:48    │ │  countdown bar
│ └──────────────────────────┘ │
└──────────────────────────────┘
 Detail:
┌──────────────────────────────┐
│ ←  Offer · 150 Plates        │
│ [ photo carousel 16:9      ] │
│ Reply in 7:48 ▓▓▓▓▓░░        │
│ Verdict card (full)          │
│ Dishes                       │
│ Dal makhani · 150 Plates …   │
│ Arrives about 11:40 pm       │  Expected Arrival
│ Why you: 3.2 km, 150 waiting,│  Match Reason
│ 2 h to spare                 │
├──────────────────────────────┤
│ [ Reject ]  [ Accept 150 ]   │  sticky CTA bar
└──────────────────────────────┘
 Accept → stepper "How many Plates?" (≤ offered) → Decision sheet.
```

## Desktop
Split view (Untitled UI): Offer list left (cards with countdown), detail right with sticky action bar.

## Components
Tabs, Offer card, Reply Window countdown, photo carousel, [Verdict card + Decision sheet + Spoilage Clock](safety-components.md), stepper, sticky CTA bar.

## States
| State | Shows |
|---|---|
| Loading | Card skeletons |
| Empty | Illustration + "No Offers now" + next Meal Service Headcount (or "Enter Headcount" button) |
| New Offer | Highlighted card (primary container border), countdown |
| Reminder | Card pulses once + sound/vibration; countdown turns amber at ≤ 2 min |
| Detail | Photos, Dishes + amounts, Verdict + Reasons, Safe-until, Expected Arrival, Match Reason, Caution note |
| Accepting | Plates stepper (≤ offered), then Decision sheet |
| Accepted | Card moves to Accepted tab: "Finding a Volunteer" + Cancel (with Reason) until pickup |
| Rejected | Snackbar "Offer rejected"; card removed |
| Late / taken | "Already offered elsewhere" (card greyed) |
| Withdrawn | "Donor withdrew this Offer" |
| Conflict / error / offline | As Decision sheet |

## Copy
| EN | HI note |
|---|---|
| Offers · New · Accepted | "ऑफ़र · नए · स्वीकार किए" |
| Reply in {mm:ss} | "{mm:ss} में जवाब दें" |
| Why you: {Match Reason} | "आपको क्यों: {Match Reason}" |
| Accept {n} · Reject | "{n} स्वीकार करें · मना करें" |
| No Offers now | "अभी कोई ऑफ़र नहीं" |
| Finding a Volunteer | "वॉलंटियर ढूँढ रहे हैं" |
