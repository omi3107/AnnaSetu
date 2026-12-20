# Screen: Landing (public home)

| | |
|---|---|
| Route | `/` when signed out (today `/` is a placeholder `HomePage`) |
| Who | Public viewer (judges, journalists), any role before sign-in |
| Tier | Built in redesign (new screen; data from existing `/public/impact`) |
| Spec / decisions | [impact-dashboard spec](../../specs/impact-dashboard.md) · D50, D51, D57, D112 |

## Purpose
Explain AnnaSetu in five seconds and offer two doors: **Sign in** and **See impact**. Live Meals Served proves it is real.

## Mobile layout
```
┌──────────────────────────────┐
│ ◉ AnnaSetu      [हिं/EN] [❄] │  transparent top bar on hero
│ ·  ˙  ·   ˙   ·   ˙   ·  ˙   │
│ Warm food from today's       │  headline (white), frost on card edge
│ functions, to shelters       │
│ tonight.                     │
│ ┌──────────────────────────┐ │
│ │ 12,480 Meals Served      │ │  hero stat card, frost top edge
│ │ this winter · Delhi      │ │
│ └──────────────────────────┘ │
│ [   Sign in   ] [See impact] │  filled + tonal, 48 px
│ ░░░░░ mist ░░░░░░░░░░░░░░░░░ │  ── hero ends (~60 % of viewport)
├──────────────────────────────┤
│ How it works                 │  plain surface from here
│ ① Speak  ② Safety check      │  3 step cards, horizontal scroll
│ ③ Delivered with live map    │
│ For donors · shelters ·      │  3 role cards → Sign in
│ volunteers                   │
│ Safe food, honestly counted  │  "% served within safe time" tile
│ footer: Impact · Terms       │
└──────────────────────────────┘
```

## Desktop
Untitled UI hero section: left text + CTAs, right a phone mock of the Job screen (our own screenshot); snow across the hero only. Below: 3-column "How it works", role cards, impact tiles row.

## Components
Winter layer, hero stat card, filled + tonal buttons, step cards (M3 outlined cards), role cards, impact tile, footer links.

## States
| State | Shows |
|---|---|
| Loading | Stat card skeleton (number block shimmer) |
| Normal | Live Meals Served (this winter) |
| No data yet | Stat card reads "Starting this winter" (no zero number) |
| Error | Stat card hidden; rest of page works |
| Signed in | Not shown: `/` goes to role home |
| Reduced motion / snow off | Static frame / gradient only |

## Copy
| EN | HI note |
|---|---|
| Warm food from today's functions, to shelters tonight. | "आज के समारोहों का गरम खाना, आज रात शेल्टरों तक।" |
| {n} Meals Served this winter | "इस सर्दी {n} भोजन परोसे गए" (Meal Served term) |
| Sign in · See impact | "साइन इन करें" · "असर देखें" |
| How it works: Speak · Safety check · Delivered | "कैसे काम करता है: बोलें · सुरक्षा जाँच · पहुँचाया" |
