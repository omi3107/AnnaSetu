# Screen: Listing detail (matching progress + Donor tracking)

| | |
|---|---|
| Route | `/list/:listingId` after confirm (Matching progress + Jobs) |
| Who | Donor |
| Tier | Built |
| Spec / decisions | [matching-offers §Donor](../../specs/matching-offers.md) · [jobs-tracking §tracking view](../../specs/jobs-tracking.md) · D21–D24, D27, D75, D102, D106 |

## Purpose
"Where is my food going?" Like an order-tracking page: status timeline, one card per Share, live map on the pickup leg.

## Mobile layout
```
┌──────────────────────────────┐
│ ←  Your Listing          ⋮   │  ⋮: Withdraw, FSSAI Label
│ 300 Plates · ✓ Safe  ◔ 2:40  │  summary row + clock
│ ●━━━━●━━━━○━━━━○             │  Listed · Matched · Picked up ·
│ Listed  Matched  Picked  Del.│  Delivered (status timeline)
│ 150 of 300 Plates placed     │  progress text
│ ┌──────────────────────────┐ │  Share card
│ │ Shahdara Site 1   ✓ Accepted│
│ │ 150 Plates · 3.2 km       │ │
│ │ Why: 150 waiting, 2 h to  │ │  Match Reason
│ │ spare                     │ │
│ │ Volunteer coming · 6 min  │ │  → opens map sheet
│ └──────────────────────────┘ │
│ ┌──────────────────────────┐ │
│ │ Seelampur Site 2  ⏳ 4:12 │ │  Reply Window countdown bar
│ │ 150 Plates · offered     │ │
│ └──────────────────────────┘ │
└──────────────────────────────┘
 Map view (tap "Volunteer coming"): full-bleed map,
 pickup pin + Volunteer dot (pickup leg only, D27),
 ETA pill "6 min", bottom sheet peek:
│ ─── Arjun is on the way      │
│ 🛵 6 min · 1.8 km · Simulated │  tag when simulator
```

## Desktop
Two columns: left status timeline + Share cards; right map card (pickup leg) + FSSAI Label link.

## Components
Summary row, status timeline (horizontal on mobile header, vertical in sheet), Share cards, Reply Window countdown, Match Reason line, map + ETA pill + bottom sheet, overflow menu, [Remainder sheet](../../specs/matching-offers.md) for Exhausted.

## States
| State | Shows |
|---|---|
| Finding Sites | Skeleton Share cards + "Finding Sites…" + clock |
| Offered | Each Share: Site area, Plates, Reply Window countdown |
| Partly Matched | Accepted ✓, others pending; "x of y Plates placed" |
| Matched | All placed; Job progress per Share |
| Replanning (escalation) | Share card turns tonal: "Site didn't reply — finding another" (or Reason if rejected) |
| Exhausted | Card "No Site can take {n} Plates now" + [Keep trying] [Discard] (Reason sheet) |
| Withdrawn | Banner "You withdrew this Listing"; Offers pulled |
| Waiting for Volunteers | "Claimed x of y Plates" |
| Volunteer coming | Map + ETA, "Simulated" tag if simulator |
| Last seen | "Last seen {n} min ago" over the dot (dot greyed) |
| Delivered / Served | Timeline complete + thank-you card "150 Meals Served at Shahdara Site 1" |
| Error | Retry |

## Copy
| EN | HI note |
|---|---|
| {x} of {y} Plates placed | "{y} में से {x} प्लेट तय" |
| Why: {Match Reason} | "क्यों: {Match Reason}" |
| Site didn't reply — finding another | "साइट ने जवाब नहीं दिया — दूसरी ढूँढ रहे हैं" |
| {name} is on the way · Simulated | "{name} रास्ते में हैं · सिम्युलेटेड" |
| Keep trying · Discard | "कोशिश जारी रखें · फेंक दें" |
