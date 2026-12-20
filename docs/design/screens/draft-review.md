# Screen: Draft review (review form, Verdict, confirm)

| | |
|---|---|
| Route | `/list/:listingId` (state REVIEW) |
| Who | Donor |
| Tier | Built |
| Spec / decisions | [speak-to-list §Review form](../../specs/speak-to-list.md) · [food-safety](../../specs/food-safety.md) · D5, D6, D10, D74, D96 |

## Purpose
Check what the AI filled, fix anything, see the live preview Verdict, confirm.

## Mobile layout
```
┌──────────────────────────────┐
│ ←  Check your Listing   Saved│  auto-save indicator
│ ┌──────────────────────────┐ │  Verdict card (preview), sticky
│ │ ⚠ Caution · Safe until   │ │  collapses to a chip on scroll
│ │ 1:30 am · set by Paneer  │ │
│ │ • Cooked Time not sure:  │ │
│ │   assumed 2 h ago        │ │
│ └──────────────────────────┘ │
│ Dishes                       │
│ ┌──────────────────────────┐ │  Dish row card
│ │ Dal makhani     Veg  Hot │ │  chips: Diet, Holding State
│ │ Cooked lentils · ⚠ check │ │  low-confidence highlight
│ ├──────────────────────────┤ │
│ │ Kheer   Veg  [Indivisible●]│ │  toggle
│ └──────────────────────────┘ │
│ + Add Dish                   │
│ Plates   [ − ] 300 [ + ]     │  "from 40 kg" helper
│ Cooked   8:30 pm  ( Not sure)│
│ Pickup   Shagun Banquet, …   │
│          11:15 pm–12:00 am   │
│ Photos   [img][img]          │
├──────────────────────────────┤
│ 300 Plates · ⚠ Caution       │  sticky CTA bar
│              [  Confirm  ]   │
└──────────────────────────────┘
 Confirm → Decision sheet (see safety-components).
 Confirmed → success screen:
   ✓ Listed! · Verdict · Safe until · "Finding Sites…"
   [See progress]  [FSSAI Label]
```

## Desktop
Form left (max 640), Verdict card sticky in a right column with Spoilage preview and FSSAI Label link.

## Components
[Verdict card](safety-components.md), Dish row card, chips, switch (Indivisible), stepper, time field with "Not sure" chip, address field, photo strip, sticky CTA bar, Decision sheet, success screen.

## States
| State | Shows |
|---|---|
| Loading | Form skeleton + Verdict card skeleton |
| Ready | All fields + preview Verdict |
| Low confidence | Field with dashed primary outline + "Please check" label (not amber: amber means Caution) |
| Gap | Field shows assumption: "Not known: we'll assume 2 h ago" |
| Invalid | Inline errors (no photo, no Dish, bad licence format); Confirm disabled with reason in the bar ("Add a photo to confirm") |
| Preview failed | Verdict card "Couldn't check safety" + Retry; Confirm disabled |
| Saving | "Saving…" → "Saved" in the app bar |
| Confirming | Decision sheet |
| Confirmed | Success screen |
| Draft expired | Full-screen empty state "This draft expired" + "Start again" |
| Offline | Banner; edits kept locally, Confirm disabled ("Connect to confirm") |

## Copy
| EN | HI note |
|---|---|
| Check your Listing | "अपनी लिस्टिंग जाँचें" |
| Please check | "कृपया जाँचें" |
| Not known: we'll assume {time} | "पता नहीं: हम {time} मानेंगे" |
| Indivisible | "बाँटा नहीं जा सकता" (glossary: Indivisible Dish) |
| Confirm · Listed! · Finding Sites… | "पक्का करें · लिस्ट हो गया! · साइट ढूँढ रहे हैं…" |
