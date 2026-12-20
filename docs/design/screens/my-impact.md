# Screen: My impact (role views + safety metrics)

| | |
|---|---|
| Route | `/impact/me` |
| Who | Donor, Volunteer, Site In-charge, Org Admin, Platform Admin (scope by role, D27) |
| Tier | Built |
| Spec / decisions | [impact-dashboard §Role views](../../specs/impact-dashboard.md) · D46, D49 (share card Designed), D51, D93, D108 |

## Purpose
"What did my effort do?" A warm, personal version of the public dashboard. Admin adds safety metrics.

## Mobile layout (Donor)
```
┌──────────────────────────────┐
│ ◉ My impact      [Donor ▾] 🔔│
│ [Today][7 days][This winter] │
│ ┌──────────────────────────┐ │  hero tile (saffron container)
│ │ 1,240 Meals Served       │ │
│ │ from your food this winter│ │
│ └──────────────────────────┘ │
│ ~620 kg saved · 9 Listings   │  secondary tiles
│ Your Listings                │
│ 20 Dec · 300 Plates · Served 280 · Discarded 20 │
│ 18 Dec · 120 Plates · Served ✓│
│ Food saved vs lost (funnel)  │  Carbon-style
└──────────────────────────────┘
```
- Volunteer: Jobs done, Plates delivered, Meals Served.
- Org Admin: per Site / Meal Service table + Headcount trend line.
- Platform Admin: all + **Safety metrics** (Unsafe/Expired accepted counts, rejections by step, % within safe time) + fairness by area + "Hide journey" action with confirm dialog.

## Desktop
Untitled UI: metric cards row, table card, chart cards; admin sees a "Safety" section with its own cards.

## Components
Period chips, hero tile, metric tiles, outcome list/table, charts (Carbon mobile / UUI desktop), dialog (hide journey).

## States
| State | Shows |
|---|---|
| Loading | Skeleton tiles |
| Donor | Own tiles + Listing outcomes (latest 10) |
| Volunteer | Own Job tiles |
| Org Admin | Per Site / Meal Service table + trend |
| Platform Admin | All + safety metrics + fairness + hide journey |
| Empty | Illustration + "Your first meal will show here" |
| Error | Retry |

## Copy
| EN | HI note |
|---|---|
| My impact | "मेरा असर" (existing nav key) |
| {n} Meals Served from your food | "आपके खाने से {n} भोजन परोसे गए" |
| Your first meal will show here | "आपका पहला भोजन यहाँ दिखेगा" |
| Safety metrics · Hide journey | "सुरक्षा आँकड़े · यात्रा छिपाएँ" |
