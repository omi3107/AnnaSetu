# Screen: Org overview + active Jobs map

| | |
|---|---|
| Route | `/org` (Overview) · `/jobs` with Org Admin active (Jobs map) |
| Who | Org Admin (Farah: desktop by day, phone at night) |
| Tier | Built (minimal); member/Site management Designed |
| Spec / decisions | [site-ops §Org Admin overview](../../specs/site-ops.md) · [jobs-tracking §Org Admin map](../../specs/jobs-tracking.md) · D12, D27, D61, D92, D107 |

## Purpose
Is every Site fed tonight? Who is on the road? What needs me? The one **desktop** shot in the demo video.

## Mobile layout
```
┌──────────────────────────────┐
│ ◉ Overview    [Org Admin ▾]🔔│
│ Needs you (2)                │  alert cards first
│ ⚠ Seelampur 2: no Headcount  │  → acts "on behalf of"
│ ⚠ Offer unanswered · 3 min   │
│ Sites                        │
│ ┌──────────────────────────┐ │  Site card
│ │ Shahdara 1 · Dinner 8 pm │ │
│ │ 180 · Received 150 · Need 30│
│ │ 1 Offer pending          │ │
│ └──────────────────────────┘ │
│ Volunteers  4 available · 2 on Job │
│ [ mini map: active Jobs   ]  │  tap → Jobs map
│ Decisions feed               │  latest accepts/rejects
│ This week: 640 Meals Served  │
├──────────────────────────────┤
│ ⌂ Overview 🗺 Jobs ★ Impact 🔔 ☺│
└──────────────────────────────┘
```
Jobs map (mobile): full-bleed map with own Sites + Volunteers on Jobs (D27), bottom sheet list of active Jobs with state chips.

## Desktop (primary for this role)
```
┌────────┬──────────────────────────────────────────────┐
│ Logo   │ Overview                 [🔔] [EN/हिं]        │
│ Overview│ ┌metric┐┌metric┐┌metric┐┌metric┐             │
│ Jobs   │ │Sites ││Need  ││On Job││Meals │             │
│ Impact │ └──────┘└──────┘└──────┘└──────┘             │
│ Alerts │ ┌ Sites table ───────────────┐┌ Jobs map ──┐ │
│        │ │Site │Next │Head│Need│Paused││  (MapLibre) │ │
│ ─────  │ │...                         ││             │ │
│ Farah  │ └────────────────────────────┘└────────────┘ │
│ Sign out│ ┌ Needs you ┐ ┌ Decisions feed ┐            │
└────────┴──────────────────────────────────────────────┘
```
Untitled UI: sidebar, metric cards, table with status badges, map card, feed list.

## Components
Alert cards, Site cards / table, Volunteer counts, map (mini + full), Job state chips, feed list, impact summary, "on behalf of" stepper/pause controls.

## States
| State | Shows |
|---|---|
| Loading | Skeleton cards/table rows |
| Normal | As above |
| Gaps | Sites missing Headcount or with unanswered Offers highlighted (amber left border + text) |
| Acting for Site | Headcount stepper / Pause labelled "On behalf of {Site}" |
| No active Jobs | Map shows own Sites only + "No Jobs on the road" |
| Active Jobs | Volunteers on Jobs, Sites, states; tap → Job detail sheet |
| Empty | "No Sites yet" (seeded in demo, shouldn't appear) |
| Error | Retry |

## Copy
| EN | HI note |
|---|---|
| Overview · Needs you · Sites · Volunteers | "सारांश · आपकी ज़रूरत · साइटें · वॉलंटियर" |
| {n} available · {m} on Job | "{n} उपलब्ध · {m} काम पर" |
| On behalf of {Site} | "{Site} की ओर से" |
| No Jobs on the road | "अभी कोई काम रास्ते में नहीं" |
