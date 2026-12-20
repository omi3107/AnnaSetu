# Screen: Site home

| | |
|---|---|
| Route | `/site` (or `/site/:siteId` for Org Admin acting for a Site) |
| Who | Site In-charge (Sunita, shared phone at a night shelter) |
| Tier | Built |
| Spec / decisions | [site-ops §Site home](../../specs/site-ops.md) · D92, D101, D107 |

## Purpose
Today at a glance: each Meal Service's Headcount, what's coming, what's still needed. Quick actions for Headcount and pause.

## Mobile layout
```
┌──────────────────────────────┐
│ ◉ Shahdara Site 1 [Site ▾] 🔔│
│ ┌──────────────────────────┐ │  next Meal Service hero card
│ │ Dinner · 8–10 pm   NEXT  │ │  primary container
│ │ Headcount   [−] 180 [+]  │ │  stepper inline
│ │ Received 150 · Need 30   │ │  big numbers
│ │ ▓▓▓▓▓▓▓▓▓▓▓▓░░░ 83 %     │ │  progress (hunger gap closed)
│ └──────────────────────────┘ │
│  ⊕ Offers(1)  ⏸ Pause  ⚙ Set │  quick actions row (round 56 px)
│ Coming to you                │
│ ┌──────────────────────────┐ │  incoming Job card
│ │ 🛵 150 Plates · 6 min     │ │
│ │ ✓ Safe · until 1:30 am   │ │  → Site delivery
│ └──────────────────────────┘ │
│ Later today                  │
│ Breakfast · 7–8 am  —  enter │  compact Meal Service rows
│ Headcount                    │
│ This week: 640 Meals Served  │  weekly ImpactSummary card
├──────────────────────────────┤
│ ⌂ Site  ⊕ Offers  🛵 Deliv. 🔔 ☺│
└──────────────────────────────┘
```

## Desktop
Untitled UI page: metric cards row (Headcount, Received, Need per service), table of Meal Services, side panel "Coming to you".

## Components
Hero Meal Service card, stepper, progress bar, quick-action row, incoming Job card, compact rows, impact summary card, banners.

## States
| State | Shows |
|---|---|
| Loading | Hero card skeleton |
| Normal | As above; next service highlighted |
| Headcount missing | Hero card shows prompt "Enter Headcount for Dinner" + [Same as yesterday (172)] |
| Estimated | Badge "Estimated from capacity" next to Headcount |
| Paused | Top banner "Offers paused until {time}" + [Resume] |
| Saving | Inline spinner on stepper |
| Error | "Couldn't save" + Retry; value kept |
| Offline | Last known numbers + "Can't update offline" (stepper disabled) |
| Acting for Site (Org Admin) | Label "On behalf of {Site}" under the title |

## Copy
| EN | HI note |
|---|---|
| Headcount · Received · Need | "लोगों की संख्या · मिला · ज़रूरत" (glossary terms: keep "Headcount" meaning) |
| Enter Headcount for {Meal Service} | "{Meal Service} के लिए संख्या डालें" |
| Same as yesterday ({n}) | "कल जितने ({n})" |
| Offers paused until {time} · Resume | "{time} तक ऑफ़र रुके हैं · फिर शुरू करें" |
| Coming to you | "आपके पास आ रहा है" |
