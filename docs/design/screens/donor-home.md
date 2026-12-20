# Screen: Donor home

| | |
|---|---|
| Route | `/` (Donor active) — today a placeholder `HomePage` |
| Who | Donor (Rajesh, caterer at a winter wedding) |
| Tier | Built in redesign (data: `GET /listings?state=`, `/impact/me`) |
| Spec / decisions | [speak-to-list](../../specs/speak-to-list.md) · [matching-offers §Donor](../../specs/matching-offers.md) · D2, D59 |

## Purpose
Zomato-style home feed: what is happening with my Listings now, and one big way to list more food.

## Mobile layout
```
┌──────────────────────────────┐
│ ◉ Home          [Donor ▾] 🔔 │
│ Good evening, Rajesh         │  title-lg
│ Sharma Caterers · East Delhi │  body-md muted (pickup area)
│ ┌────────┐┌────────┐┌───────┐│  quick-action chips (scroll)
│ │🎙 List ││📄 Labels││★ Impact││
│ └────────┘└────────┘└───────┘│
│ Active now                   │  section title
│ ┌──────────────────────────┐ │  Listing card
│ │ [photo] Dal makhani, jeera│ │
│ │ rice, paneer, kheer      │ │
│ │ 300 Plates · ✓ Safe      │ │  Verdict badge
│ │ ⏱ 2:40 left              │ │  Spoilage Clock (small)
│ │ ●──●──○──○  Matched       │ │  mini status timeline
│ │ 150 → Shahdara 1 ✓       │ │
│ │ 150 → finding another…   │ │
│ └──────────────────────────┘ │
│ Earlier                      │
│ 120 Plates · Served ✓  Sat   │  compact rows
│ This winter: 1,240 Meals     │  impact card (saffron container)
│ Served from your food        │
│              ┌─────────────┐ │
│              │ 🎙 List food │ │  extended FAB, secondary colour
│              └─────────────┘ │
├──────────────────────────────┤
│  ⌂ Home   ★ My impact  🔔  ☺ │
└──────────────────────────────┘
```
Tap a Listing card → [Listing detail](listing-detail.md). Draft cards show "Draft · continue" → [Draft review](draft-review.md).

## Desktop
Untitled UI dashboard: header "Your Listings" + primary button "List food"; table of Listings (Dishes, Plates, Verdict, Safe-until, state, Shares) + impact metric cards on the right.

## Components
Top app bar, quick-action chips, Listing card (elevated), Verdict badge, small Spoilage Clock, mini timeline, impact card, extended FAB, bottom nav.

## States
| State | Shows |
|---|---|
| Loading | 2 card skeletons |
| First time (no Listings) | Illustration + "Got leftover food? Speak, add a photo, we'll find a shelter." + big "List food" |
| Active Listings | Cards, newest first; Expired or Unsafe cards show the red badge + "Needs your decision" |
| Draft in progress | Card "Draft · continue" |
| Only past | "Nothing active" + Earlier list |
| Offline | Banner "You're offline. Showing last known." |
| Error | Inline card "Couldn't load your Listings" + Retry |
| Suspended | Suspended banner; FAB hidden |

## Copy
| EN | HI note |
|---|---|
| Good evening, {name} | "शुभ संध्या, {name}" |
| Active now · Earlier | "अभी चल रहा · पहले के" |
| List food | "खाना लिस्ट करें" (existing nav key) |
| Got leftover food? Speak, add a photo, we'll find a shelter. | "खाना बचा है? बोलिए, फ़ोटो डालिए, हम शेल्टर ढूँढ देंगे।" |
| {n} Meals Served from your food | "आपके खाने से {n} भोजन परोसे गए" |
