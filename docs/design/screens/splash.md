# Screen: Splash

| | |
|---|---|
| Route | none (shown on app launch, before the first route renders) |
| Who | Everyone |
| Tier | Built in redesign (new; today the app opens straight to a route) |
| Spec / decisions | [design.md §8](../design.md#8-winter-effect-to-match-the-users-reference) · D57, D112 · PWA D55 |

## Purpose
A calm, branded first second while the app loads auth state. Sets the winter mood for the demo video.

## Mobile layout
```
┌──────────────────────────────┐
│ ·  ˙   ·    ˙  ·   ˙ ·  [❄] │  snow (3 layers) on winter sky
│   ˙   ·   ˙     ·    ˙      │
│                              │
│          ( logo )            │  logo mark 96 px, soft saffron glow
│         AnnaSetu             │  display, white
│   Surplus food, safely to    │  body-lg, white 90 %
│      those who need it       │
│                              │
│ ˙  ·    ˙   ·  ˙   ·   ˙  ·  │
│ ░░░░░░ mist band ░░░░░░░░░░░ │
└──────────────────────────────┘
```
- Shows at least 800 ms, at most until auth resolves (cap 2.5 s, then route renders anyway).
- Fades to Landing (signed out) or the role home (signed in) with `durLong` cross-fade; instant with reduced motion.
- PWA manifest `background_color` = `winterSkyTop` so the OS splash and this screen blend.

## Desktop
Same, centred; snow fills the window (max 220 flakes).

## Components
Winter layer (canvas + CSS frost/mist), logo, snow toggle (top-right, 48 px).

## States
| State | Shows |
|---|---|
| Loading auth | As above |
| Reduced motion | Static snow frame, no fade |
| Snow off | Sky gradient only |
| Offline | Same; next screen shows the offline banner |

## Copy
| EN | HI note |
|---|---|
| AnnaSetu | Keep Latin "AnnaSetu"; subtitle "अन्नसेतु" under it in Hindi mode |
| Surplus food, safely to those who need it | "बचा हुआ खाना, सुरक्षित रूप से ज़रूरतमंदों तक" |
| Snow effect: On / Off | "बर्फ़ का असर: चालू / बंद" |
