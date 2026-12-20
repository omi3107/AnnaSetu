# AnnaSetu UI/UX design

Redesign of the whole app so the demo looks polished on a **phone (≈390×844)**. Desktop is secondary.
Docs only; implementation follows in a later session. Decision: D112 (kits, inspiration, winter effect). ADR: [0006](../adr/0006-carbon-for-mobile-charts.md) (Carbon back for mobile charts, changes D56).

Screens: [README.md](README.md) (index in demo-video order) → `screens/*.md`.
Words in UI copy come from [GLOSSARY.md](../../GLOSSARY.md) (Listing, Share, Offer, Job, Plate, Verdict, Safe-until, Spoilage Clock, Meal Served …). Never invent synonyms ("order", "dish card", "expiry").

---

## 1. Principles

1. **One clear next step per screen.** Each task screen has one primary action, in a sticky bottom bar on mobile. (Personas: busy caterer, shelter staff on a shared phone, volunteer on a scooter.)
2. **Status first.** Where something is moving (Listing, Offer, Job), the top of the screen says the state in plain words + a status timeline.
3. **Safety is never decoration.** Verdicts always show icon + label + colour (D52). Nothing animated, blurred or decorative sits behind a Verdict, Spoilage Clock or Decision (D57).
4. **Notify, never block (D6).** Unsafe/Expired never hides the accept button; it asks for a Reason. Design never greys out a Decision for safety alone.
5. **Thumb-first.** Primary actions in the bottom 40 % of the screen; targets ≥ 48 px; one-hand use; works with gloves (Volunteer).
6. **Fast feel on slow networks.** Skeletons (not spinners) for lists and cards; optimistic chips for toggles; show "last updated {time}" when stale.
7. **Privacy by role (D27).** A screen only draws the map layers and addresses the role may see. The server already filters; design never adds a placeholder hinting at hidden data (e.g. no blurred address).
8. **Winter only at the door.** Snow/frost/mist only on Splash, Landing and Sign-in (§8). Task screens are plain.
9. **Hindi and English equal (D29).** Every layout must hold Hindi strings ~30 % longer without truncating actions.

## 2. Inspiration: Zomato-style skeletons (patterns only)

We follow the **structure and feel** of a food-delivery app. We never copy Zomato's brand, logo, red colour, names, illustrations, icons or copy.

| Pattern | Where in AnnaSetu |
|---|---|
| **Home feed of cards**: header with context (location/role), quick-action chips, then cards | Donor home (active Listings), Volunteer Jobs (open Shares), Site home (today's Meal Services) |
| **Bottom navigation** (3–5 tabs) with badges | All signed-in roles, role-aware (§4.3) |
| **Big floating action** for the main job | Donor "List food" (extended FAB) |
| **Order-status timeline** (vertical steps with time stamps) | Listing detail, Job screen, Site delivery, Journey of a meal |
| **Live tracking map + bottom sheet** (map full-bleed, ETA pill, draggable sheet: peek / half / full) | Job screen (Volunteer), Listing detail tracking (Donor), incoming delivery (Site In-charge) |
| **Sticky bottom CTA bar** with summary on the left, action on the right | Draft review "Confirm", Offer detail "I accept", Claim "Claim {n} Plates" |
| **Quick actions row** (round icon buttons with labels) | Site home (Headcount, Pause, Settings), Job screen (Navigate, Call-free help, Drop out) |
| **Shimmer skeletons** | All lists and cards |
| **Snackbar** for undo/confirmation, **banner** for blocking states | Notifications toast, offline banner |
| **Thank-you moment** after completion | Delivered (Volunteer), Listing fully Matched (Donor), Site Outcome Served |

## 3. Design tokens

One set in `frontend/src/design/tokens.ts`, exposed as `--as-*` CSS variables (existing pattern, D56). Both shells and all three kits read these, so mobile (M3) and desktop (Untitled UI) look like one product. **Light theme only**: no spec needs dark; the demo is recorded in light. Dark = Designed.

Values below replace the current placeholders. Contrast ratios are targets to check with a tool during build (not yet measured).

### 3.1 Colour

Brand idea: **winter indigo** (night, cold, trust) + **saffron warmth** (hot food). Distinct from Zomato's red and from the Verdict colours.

| Token | Value | Use |
|---|---|---|
| `primary` | `#1F4E8C` | Main buttons, active nav, links |
| `onPrimary` | `#FFFFFF` | Text on primary |
| `primaryContainer` | `#D8E4F6` | Selected chips, active nav pill, info cards |
| `onPrimaryContainer` | `#0B2547` | |
| `secondary` | `#C2571A` | Saffron accent: FAB, highlights, "Meals Served" numbers |
| `onSecondary` | `#FFFFFF` | |
| `secondaryContainer` | `#FCE3D3` | Warm cards (thank-you, impact tiles) |
| `onSecondaryContainer` | `#4A1D05` | |
| `surface` | `#F7F9FC` | App background |
| `surfaceContainerLow` | `#FFFFFF` | Cards |
| `surfaceContainer` | `#EEF2F7` | Grouped sections, bottom sheet |
| `surfaceContainerHigh` | `#E4EAF2` | Inputs, skeleton base |
| `onSurface` | `#141C26` | Body text |
| `onSurfaceMuted` | `#4F5B68` | Secondary text (≥ 4.5:1 on surface) |
| `outline` | `#C3CCD7` | Borders, dividers |
| `outlineStrong` | `#8794A3` | Input borders (≥ 3:1) |
| `verdictSafe` / `verdictSafeContainer` | `#1B7F4B` / `#DDF3E6` | Safe badge (with ✓ icon + "Safe") |
| `verdictCaution` / `verdictCautionContainer` | `#8A5300` / `#FDF0D2` | Caution badge (⚠ + "Caution"); darker than before for text contrast |
| `verdictUnsafe` / `verdictUnsafeContainer` | `#B42318` / `#FDE4E1` | Unsafe badge (⛔ + "Unsafe"), Expired banner |
| `error` / `onError` | `#B42318` / `#FFFFFF` | Form errors (same hue as Unsafe; always with text) |
| `success` | `#1B7F4B` | Done states that are not Verdicts |
| `scrim` | `rgba(11,22,38,0.45)` | Behind sheets and dialogs |
| `mapRoute` | `#1F4E8C` | Route line |
| `mapVolunteer` | `#C2571A` | Volunteer dot (with pulse ring) |
| `winterSkyTop` / `winterSkyBottom` | `#0E2A4F` / `#5B8FC7` | Hero gradient (Splash/Landing/Sign-in only) |
| `frost` | `rgba(255,255,255,0.72)` | Frost edge, snow, mist |

Chart colours are in §7, not here, so chart palettes can change per kit without touching brand.

### 3.2 Type

Font: **Noto Sans + Noto Sans Devanagari** (already set; one family covers both scripts so line heights match). Numbers use `font-variant-numeric: tabular-nums` (clocks, counts).

| Token (M3 role) | Size / line | Weight | Use |
|---|---|---|---|
| `display` | 40 / 48 | 700 | Hero headline, big impact numbers |
| `headline` | 28 / 36 | 700 | Screen title on hero and empty states |
| `title-lg` | 22 / 28 | 600 | Top app bar title, sheet title |
| `title-md` | 16 / 24 | 600 | Card titles |
| `body-lg` | 16 / 24 | 400 | Default body |
| `body-md` | 14 / 20 | 400 | Secondary lines |
| `label-lg` | 14 / 20 | 600 | Buttons, chips, tabs |
| `label-sm` | 12 / 16 | 600 | Badges, captions, timeline times |

Devanagari: add +2 px line height for `body-*` and `label-*` when `lang="hi"` (matras clip otherwise). Never set text below 12 px.

### 3.3 Spacing, radius, elevation, size

| Spacing | `xs 4` · `sm 8` · `md 16` · `lg 24` · `xl 32` · `xxl 48` (px). Screen side padding 16 (mobile), 32 (desktop). Card inner padding 16. Gap between cards 12. |
|---|---|
| **Radius** | `sm 8` (inputs, chips) · `md 12` (cards) · `lg 20` (FAB, image tiles) · `xl 28` (bottom sheet top corners, dialogs) · `full` (pills, avatars) |
| **Elevation** | `0` flat · `1` cards `0 1 2 rgba(20,28,38,.08), 0 1 3 rgba(20,28,38,.06)` · `2` sticky bars, FAB `0 4 8 rgba(20,28,38,.12)` · `3` sheets, dialogs `0 8 24 rgba(20,28,38,.18)`. Desktop uses Untitled UI shadow-xs/sm/lg mapped to 1/2/3. |
| **Size** | touch target 48 · top bar 64 · bottom nav 80 · sticky CTA bar 72 + safe-area · FAB 56 (extended) · sidebar 280 · max content width desktop 1200 |

### 3.4 Motion

| Token | Value | Use |
|---|---|---|
| `easeStandard` | `cubic-bezier(0.2, 0, 0, 1)` | Most transitions |
| `easeEmphasizedDecel` | `cubic-bezier(0.05, 0.7, 0.1, 1)` | Sheets and screens entering |
| `easeEmphasizedAccel` | `cubic-bezier(0.3, 0, 0.8, 0.15)` | Leaving |
| `durShort` / `durMedium` / `durLong` | 150 / 300 / 500 ms | Chips & toggles / sheets & cards / screen and map camera |

Rules: animate state changes that carry meaning (timeline step lighting up, count tick, sheet open). No idle animation on task screens except the Volunteer dot pulse and the recording level meter. `prefers-reduced-motion: reduce` → all durations 0, no map camera ease, no pulse, static journey (already built for the dashboard), winter effect static (§8).

## 4. Kits, breakpoints, shells

### 4.1 Which kit where

| | Mobile shell (< 1024 px) | Desktop shell (≥ 1024 px) |
|---|---|---|
| UI components & style | **Material 3** (m3.material.io) | **Untitled UI** (untitledui.com) |
| Charts & diagrams (impact, funnel, hunger gap, calendar, safety metrics) | **Carbon Design System** data-vis guidelines (carbondesignsystem.com) | **Untitled UI** chart style |
| Maps | MapLibre, styled with our tokens (both) | same |
| Winter effect | Splash, Landing, Sign-in only (both) | same |

How the kits are used (no install decided here, ask the user first per CLAUDE.md):
- We follow each kit's **component anatomy, states and spacing**, built on our tokens. A package (e.g. Material Web, Untitled UI React free, `@carbon/charts-react`) is optional; licences and bundle size checked before any install.
- Carbon on mobile means Carbon's **chart anatomy, palette, axis, legend, tooltip and accessibility rules** applied to our existing SVG charts (`features/impact-dashboard/charts.tsx`). No Carbon UI components (buttons, tables) on mobile: those stay M3.

### 4.2 Breakpoints

| Name | Width | Shell | Navigation |
|---|---|---|---|
| Compact | < 600 | Mobile (M3) | Bottom navigation bar |
| Medium | 600–1023 | Mobile (M3) | Navigation rail on the left; content max 720 centred |
| Expanded | ≥ 1024 | Desktop (Untitled UI) | Sidebar 280 + header; content max 1200 |

`tokens.breakpoint.desktop = 1024` stays. Add `medium: 600`.

### 4.3 Role-aware navigation (fixes today's 10-item nav)

Bottom bar shows **3–5 destinations for the active role** (M3 limit). Others reach through screens or Account.

| Role | Tabs (icon · label) |
|---|---|
| Donor | Home · **List food** (extended FAB above bar, not a tab) · My impact · Alerts · Account |
| Site In-charge | Site · Offers (badge) · Deliveries (badge) · Alerts · Account |
| Volunteer | Jobs · My impact · Alerts · Account |
| Org Admin | Overview · Jobs map · Impact · Alerts · Account |
| Platform Admin | Admin · Impact · Alerts · Account |
| Signed out | No bottom bar. Top bar: logo · language · "Sign in" |

Top app bar (signed in): logo mark + title (screen name) · role chip (Role switcher) · bell. Language toggle lives in Account and on hero screens; on task screens it is in the top bar overflow menu (⋮) so the demo can still switch in one tap.

Desktop: Untitled UI sidebar with the same destinations + logo, role switcher at the top of the sidebar, user card + sign-out at the bottom; header with page title, breadcrumbs, bell, language.

## 5. Components

Every component reads tokens. "M3" = Material 3 component on mobile, "UUI" = Untitled UI on desktop.

| AnnaSetu component | M3 (mobile) | Untitled UI (desktop) | Notes |
|---|---|---|---|
| App bar | Top app bar (small / center-aligned on hero) | Header + breadcrumbs | |
| Navigation | Navigation bar / rail | Sidebar navigation | Role-aware (§4.3) |
| Primary action | Filled button; Extended FAB (List food) | Primary button (lg) | One per screen |
| Secondary | Tonal / outlined button | Secondary / tertiary button | |
| Sticky CTA bar | Bottom app bar pattern | Sticky footer in card / page action bar | Summary left, action right |
| Listing / Share / Job card | Elevated card | Card with header + badge | Same content order both sizes |
| Status timeline | List + custom steps | Progress steps (vertical) | Done ✓ / current ● / next ○, time stamp |
| Verdict badge | Assist chip (non-interactive) | Badge (pill, with icon) | Icon + label + colour, always |
| Verdict card | Outlined card | Alert-style card | See [safety-components](screens/safety-components.md) |
| Spoilage Clock | Custom (ring + h:mm) | Same + progress bar | tabular numbers |
| Reply Window countdown | Linear progress + mm:ss | Progress bar | Amber at ≤ 2 min |
| Decision sheet | Modal bottom sheet | Modal (md) | Reason field required when needed |
| Bottom sheet (map) | Standard bottom sheet, 3 snap points | Right side panel 400 px | |
| Stepper (Plates, Headcount) | Custom: −  value  + (48 px buttons), tap value to type | Number input with +/- | |
| Chips (period, filters, Holding State) | Filter / input chips | Button group / tabs | |
| Toggle (Availability, push) | Switch | Toggle | Label says the state in words |
| Text field | Outlined text field | Input field | Error text below, never colour only |
| Mic button | Large FAB (96 px) with level ring | Same, 72 px | D66 states |
| Photo slot | Card with + / thumbnail | File upload tile | 1 required |
| List | List items (2-line) | Table (desktop lists ≥ 5 columns) | Platform Admin, Org Sites |
| Tabs | Primary tabs | Tabs (underline) | Offers: New / Accepted |
| Snackbar / banner | Snackbar; banner (top, inline) | Notification toast; alert banner | Offline, paused, suspended |
| Badge | Badge (small / large) | Badge | Counts on bell and tabs |
| Skeleton | Shimmer blocks in card shape | Same | Respect reduced motion (no shimmer, static grey) |
| Empty state | Illustration (our own, simple line art) + title + action | Empty state component | Never blank screens |
| Dialog | Basic dialog (confirm destructive only) | Modal | Withdraw, Drop out, Sign out |
| Map | MapLibre full-bleed + ETA pill + recenter FAB | MapLibre in card | Layers per role (D27) |
| Impact tile | Card with big number | Metric card (UUI) | Number, label, one-line meaning |
| Charts | Carbon anatomy | UUI charts | §7 |

Icons: **Material Symbols Rounded** (Apache 2.0) on mobile, **Untitled UI icons (free set)** on desktop; same metaphor per concept (e.g. "restaurant" / "plate" for Plates, "schedule" for Safe-until, "local_shipping"/"two_wheeler" for Job). Licence check before adding.

## 6. Screen anatomy (mobile)

```
┌──────────────────────────────┐  status bar (safe-area-top)
│ ◉ Title          [Role ▾] 🔔 │  top app bar 64
├──────────────────────────────┤
│ state banner (if any)        │  offline / paused / suspended
│                              │
│  content (scroll)            │  16 side padding
│                              │
├──────────────────────────────┤
│ summary          [ Action ]  │  sticky CTA bar 72 (task screens)
├──────────────────────────────┤
│  ⌂     ▣     ★     🔔    ☺   │  bottom nav 80 (+ safe-area-bottom)
└──────────────────────────────┘
```
Task flows that need full focus (Speak-to-List capture, Job screen, Decision sheet) hide the bottom nav and show a back arrow.

## 7. Charts and diagrams

Views (D53): Hunger gap closed (bars per area), Food saved vs lost (funnel), Festive calendar (calendar heatmap), plus Safety metrics (admin) and Org trend. All keep their **text table alternative** (already built) and a one-line "what this means" (D52).

### 7.1 Mobile: Carbon data-vis rules

- **Palette**: Carbon categorical (light) in order: purple 70 `#6929C4`, cyan 50 `#1192E8`, teal 70 `#005D5D`, magenta 70 `#9F1853`, … ; sequential (calendar, hotspots): Carbon blue 10→90 `#EDF5FF #D0E2FF #A6C8FF #78A9FF #4589FF #0F62FE #0043CE #002D9C #001D6C`. Values from Carbon's published palette; confirm against carbondesignsystem.com when building.
- Never use Verdict green/amber/red as series colours (they mean safety).
- **Anatomy**: title (`title-md`), one-line subtitle "what this means", chart, legend below (not right) on compact, source/updated line.
- **Axes**: y-axis starts at 0 for bars; max 5 ticks; gridlines `outline` 1 px; labels `label-sm`.
- **Tooltip**: tap a bar/cell → tooltip card with value + unit in words; second tap or tap outside closes. Keyboard focus moves bar to bar.
- **Funnel**: horizontal bars in order Listed → Delivered → Served → Discarded, each label shows count and % of Listed; Discarded uses a hatch pattern + label (not red).
- **Hunger gap**: horizontal bars per area (long Hindi area names fit), 0–100 %, a 100 % reference line.
- **Calendar**: 7-row week grid, 1 Nov–28 Feb, sequential blue, "No data" cells in `surfaceContainerHigh` with a diagonal pattern.
- Charts fit 358 px width (390 − 2×16) without horizontal scroll.

### 7.2 Desktop: Untitled UI charts

- Cards with header (title, subtitle, period button group), chart, footer with "View table".
- Line/area: brand `primary` line 2 px, gradient fill to transparent; bars `primary` with `primaryContainer` for comparison; gray-200 gridlines.
- Same data, same order, same "what this means" as mobile; only styling differs.

### 7.3 Map as diagram

3D hotspot map (built): extrusion colour from Carbon sequential blue (mobile) / primary scale (desktop), height = Meals Served. Legend chip "Taller = more meals". No Volunteer positions in public (D27).

## 8. Winter effect (to match the user's reference)

> **Status: our own best design. To match the user's reference image and website when they share them**; colours, flake style, density and the frost/mist mix may change then. D57 described a pixel-style snow from the Winter Hacks hero; the user now asks for a *realistic but light* effect, so this section uses soft round flakes and keeps the pixel mascot optional until the reference settles it.

### 8.1 Where

| Screen | Effect |
|---|---|
| Splash | Full: sky gradient, 3-layer snow, mist band at bottom |
| Landing | Hero section only (top ≈ 60 % of first viewport); content below is plain |
| Sign-in | Hero header strip (top ≈ 35 %) behind logo; the form card sits on plain surface |
| Public impact dashboard | Optional light frost on the header strip only, never behind numbers (D57, impact spec). Default **off** for the demo to keep it clean |
| Every other screen | **Never** |

The layer has `pointer-events: none`, `aria-hidden="true"`, and sits under content (`z-index` below text, above background).

### 8.2 Look

- **Sky**: vertical gradient `winterSkyTop → winterSkyBottom`; faint radial glow behind the logo/headline (warm saffron 8 % opacity, like steam from hot food: the "warm food on a cold night" story).
- **Snow, 3 depth layers** (parallax):
  | Layer | Size | Speed | Opacity | Blur | Share |
  |---|---|---|---|---|---|
  | Far | 1–2 px | 20–35 px/s | 0.35 | 0 | 50 % |
  | Mid | 2–4 px | 35–60 px/s | 0.6 | 0 | 35 % |
  | Near | 5–8 px | 60–90 px/s | 0.85 | 1–2 px (drawn as radial gradient, not CSS filter) | 15 % |
  Each flake sways with a sine drift (amplitude 6–20 px, period 3–7 s). Wind: gentle constant drift 6 px/s to the right; a **gust** every 12–20 s ramps wind to 40 px/s over 1.5 s and back.
- **Frost**: CSS only. Inner glow on hero card top edges (`box-shadow: inset 0 1px 0 frost`) + a soft white gradient along the top edge of the headline card; optional tiny snow cap (SVG path) on the hero card top edge.
- **Mist**: two wide semi-transparent white gradient bands at the bottom of the hero, `opacity .12–.2`, drifting horizontally 60 s loop (CSS `transform`, GPU).
- Text on the hero: white `display`/`headline` with a scrim so contrast ≥ 4.5:1 at every frame (flakes never pass under text at >0.4 opacity: the near layer is masked out behind the headline box).

### 8.3 Performance budget (phone)

- One `<canvas>` per hero, sized to the hero box, `devicePixelRatio` capped at 2.
- Flake count = area-based: ~1 flake per 3 000 px² of hero, **max 140** on phone, **max 220** desktop; halve when `navigator.hardwareConcurrency ≤ 4` or `deviceMemory ≤ 4`.
- `requestAnimationFrame`, frame time budget < 4 ms on a mid-range Android; if 3 consecutive frames take > 24 ms, halve flakes once.
- Pause when the tab is hidden (`visibilitychange`) or the hero scrolls off (IntersectionObserver); stop and free on route change.
- No library. Pure canvas 2D + CSS. Code size target < 3 kB gzipped. Lives in `frontend/src/design/winter/` (shared, hero screens import it).

### 8.4 Reduced motion and toggle

- `prefers-reduced-motion: reduce` → no animation: paint one static frame of snow (far + mid layers only) and the frost; mist static.
- **Toggle**: icon button (❄ "Snow on" / "Snow off") in the top-right of each hero screen, 48 px, `aria-pressed`. Saved in `localStorage` key `as.winterFx` (`on` | `off`). Default: `on`, or `off` when reduced motion is set (user can still turn on, which then shows the static frame).
- Copy: "Snow effect" / "बर्फ़ का असर" with state "On"/"Off" ("चालू"/"बंद").

### 8.5 To settle with the user's reference

Flake shape (round dots vs crystal shapes vs pixel squares), density, sky colours, whether frost appears on cards, mist on/off, pixel mascot yes/no, whether the effect should also sit faintly on the public dashboard header.

## 9. Hindi / English and accessibility

**Language**
- Toggle on hero screens, Account, and top-bar overflow; choice persists (existing `LanguageSwitch`).
- All copy through react-i18next keys; Reasons and Match Reasons from codes (D82). No text baked into images.
- Numbers in Western digits in both languages (matches demo data and FSSAI label); times 12-hour with "am/pm" in English, "सुबह/शाम/रात" style left to i18n.
- Layout: buttons grow to two lines rather than truncate; chips wrap; never fixed widths on labels.
- Hindi notes in each screen doc give the intent; final strings live in `frontend/src/i18n/locales/hi.json` (reuse existing keys where present).

**Accessibility (WCAG 2.2 AA target)**
- Contrast: text ≥ 4.5:1, large text and UI parts ≥ 3:1. Verdict and chart colours never carry meaning alone.
- Touch targets ≥ 48×48, 8 px apart.
- Every screen has one `h1` (top app bar title); landmarks: header, nav, main.
- Live regions: Spoilage Clock announces only at thresholds (50 %, 15 min, Expired), not every minute; toasts `role="status"`, action-needed banners `role="alert"`.
- Maps: always a text summary next to the map (ETA, distance, state) so the map is never the only source.
- Bottom sheets: focus trapped, Esc / back closes, drag handle also a button.
- Forms: labels always visible (no placeholder-only), errors linked with `aria-describedby`.
- Reduced motion respected everywhere (§3.4, §8.4).

## 10. Demo-video screen order

Phone frame 390×844, light theme, English first with one Hindi switch moment (beat 2). Beats follow `docs/flow.md` §8.

| # | Screen | Shows | Role |
|---|---|---|---|
| 1 | [Splash](screens/splash.md) | Snow, logo, tagline (2 s) | — |
| 2 | [Landing](screens/landing.md) | Hero + live Meals Served; switch to Hindi and back | Public |
| 3 | [Sign-in](screens/sign-in.md) | Email + code (cut quickly) | Donor |
| 4 | [Donor home](screens/donor-home.md) | Feed, "List food" FAB | Donor |
| 5 | [Speak-to-List](screens/speak-to-list.md) | Hinglish voice, photo, Follow-up Question spoken | Donor |
| 6 | [Draft review](screens/draft-review.md) | AI-filled form, kheer Indivisible, Verdict, confirm | Donor |
| 7 | [FSSAI Label](screens/fssai-label.md) | Label (2 s) | Donor |
| 8 | [Listing detail](screens/listing-detail.md) | Shares + Match Reasons, Reply Windows | Donor |
| 9 | [Offer inbox & detail](screens/offer-inbox.md) | Sunita accepts | Site In-charge |
| 10 | [Listing detail](screens/listing-detail.md) | Escalation: "Site didn't reply — finding another" | Donor |
| 11 | [Volunteer Jobs](screens/volunteer-jobs.md) | Open Shares, Claim | Volunteer |
| 12 | [Job screen](screens/job-screen.md) | Map + sheet, Pickup Checklist, kheer Split Proof, live dot | Volunteer |
| 13 | [Listing detail](screens/listing-detail.md) (tracking) | Donor sees the dot on pickup leg | Donor |
| 14 | [Site delivery](screens/site-delivery.md) | Hand-over, I accept, Outcome Served | Site In-charge |
| 15 | [Impact dashboard](screens/impact-dashboard.md) | Tiles tick up, 3D hotspots, Journey replay | Public |
| 16 | [Org overview](screens/org-overview.md) (desktop) | One desktop shot: Sites, Jobs map | Org Admin |

## 11. Build notes for the implementation session

- Start with tokens + shells + role-aware nav (affects every screen), then shared components (Verdict card, Decision sheet, Spoilage Clock, timeline, sticky CTA, bottom sheet), then screens in demo order.
- Keep feature folders and existing components; restyle and recompose rather than rewrite logic.
- Check each screen at 390×844 and 360×800 (small Android), Hindi and English, reduced motion on.
- Ask the user before installing any kit package.
