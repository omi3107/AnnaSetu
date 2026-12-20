# Screen: Public impact dashboard

| | |
|---|---|
| Route | `/impact` (no sign-in) |
| Who | Public viewer (judges, journalists), all roles |
| Tier | Built |
| Spec / decisions | [impact-dashboard spec](../../specs/impact-dashboard.md) · D46, D48, D50–D53, D93, D108, D109 · charts: [design.md §7](../design.md#7-charts-and-diagrams) |

## Purpose
Honest, big-number proof: Meals Served, estimated kg, % served within safe time, and the 5 views in plain words. Closing beat of the demo.

## Mobile layout
```
┌──────────────────────────────┐
│ ◉ Impact · Delhi  [हिं/EN] ⋮ │
│ [Today][7 days][This winter] │  period chips
│ ┌─────────────┐┌───────────┐ │  impact tiles (2-col grid)
│ │ 12,480      ││ ~6,240 kg │ │  display numbers, count-up on
│ │ Meals Served││ food saved│ │  change (static w/ reduced motion)
│ └─────────────┘└───────────┘ │
│ ┌──────────────────────────┐ │
│ │ 96 % served within safe  │ │
│ │ time                     │ │
│ └──────────────────────────┘ │
│ Updated 10:52 pm             │
│ Live city map                │  view 4 first: most visual
│ [ 3D hotspot map 358×300   ] │  "Taller = more meals"
│ Journey of a meal            │
│ [ map strip + timeline     ] │  animated dot, steps light up
│ Hunger gap closed            │  Carbon horizontal bars
│ Shahdara ▓▓▓▓▓▓▓▓░ 83 %      │
│ What this means: …           │
│ Food saved vs lost (funnel)  │
│ Festive calendar (heatmap)   │
│ [View as table] per chart    │
└──────────────────────────────┘
```
No bottom nav when signed out (top bar has "Sign in"). Signed in: role's bottom nav.
Winter frost on the header strip is optional and **off** by default (design.md §8.1).

## Desktop
Untitled UI dashboard: header with period button group + language; 3 metric cards; map card (2/3) + journey card (1/3); charts in a 2-column card grid with "View table".

## Components
Period chips, impact tiles, stale line, 3D MapLibre hotspots (2D fallback), Journey replay, Carbon-style charts (mobile) / Untitled UI charts (desktop), table toggles, "what this means" lines, tap-for-explanation tooltips.

## States
| State | Shows |
|---|---|
| Loading | Skeleton tiles + chart placeholders |
| Normal | Tiles, chips, 5 views each with "what this means" |
| No data for period | "No meals yet today" + [Switch to This winter] |
| Stale | "Updated {time}" when cache > 2 min |
| Reduced motion | Static map camera, static journey timeline, no count-up |
| Error | Friendly message + Retry; last cached numbers if any |
| Map: zoomed in | Hotspots stay area-level (max zoom 13) |
| Map: no WebGL | 2D circles fallback |
| Journey: playing / done | Dot pickup area → Site area; full timeline + photo, Donor Type, areas, Plates, time to plate |
| Journey: none | "A journey appears after the first delivery" |
| Journey: hidden | Next most recent journey |

## Copy
| EN | HI note |
|---|---|
| Meals Served · food saved (estimate) | "भोजन परोसे गए · बचाया गया खाना (अनुमान)" |
| {p} % served within safe time | "{p}% सुरक्षित समय में परोसा गया" |
| Today · 7 days · This winter | "आज · 7 दिन · इस सर्दी" |
| Hunger gap closed · Food saved vs lost · Festive calendar | "भूख की कमी कितनी पूरी हुई · बचा बनाम बर्बाद · त्योहारों का कैलेंडर" |
| Taller = more meals | "ऊँचा = ज़्यादा भोजन" |
| View as table | "तालिका में देखें" |
