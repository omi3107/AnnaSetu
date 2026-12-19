# Spec: Impact dashboard

Status: ready-for-agent
Labels: tier:built, impact-dashboard
Decisions: D27, D46, D47, D48, D50, D51, D52, D53, D57, D73, D75, D84, D92, D93
Related docs: `docs/flow.md` §3.7 · `docs/architecture.md` §4.9 · `docs/api.md` §11 · `docs/data-model.md` (Stats)

## Problem Statement

People who give food, carry it, or fund shelters rarely see what happened to it. Donors wonder if their food was eaten; Org Admins need numbers for funders; the public doesn't know surplus food can feed the homeless in winter. Numbers that count food "listed" instead of food actually served make impact look bigger than it is. Charts full of jargon lose non-technical viewers. Showing where food went must never reveal where vulnerable people sleep or where Volunteers are.

## Solution

A public dashboard (no login) and role views show honest impact: **Meals Served** counts only Plates in confirmed Deliveries (D46), with **estimated kg** beside it (D73). Five views (D53) in plain words with big tiles, filter chips (Today / This week / This winter), a Hindi/English toggle and a one-line "what this means" under each (D52):
1. **Hunger gap closed** — % of Headcount fed per area, per Meal Service.
2. **Journey of a meal** — a recent Delivery replayed on the map with a timeline below.
3. **Food saved vs lost** — funnel: listed → delivered → served → discarded.
4. **Live city map** — 3D map with tight hotspots of Meals Served by area.
5. **Festive calendar** — heatmap of Meals Served per day across winter.

Donors see their own impact, Org Admins their Org's, and the Platform Admin everything plus safety metrics (D51).

## Tier

| Part | Tier |
|---|---|
| Stats aggregation from confirmed Deliveries | Built |
| Public dashboard: tiles + 5 views + filters + Hindi/English | Built |
| 3D map hotspots + Journey replay | Built |
| Donor / Org Admin / Platform Admin impact views | Built |
| Platform Admin safety metrics | Built |
| Impact card to share (D49), time-to-plate trend, volunteer effort, donor leaderboard, Athena export | Designed |
| CO₂ metric | n/a (D47) |

## Personas

- **Public viewer** (no account): judges, funders, citizens.
- **Donor**: wants to know their food was eaten.
- **Org Admin**: reports to funders.
- **Platform Admin**: watches safety and fairness.
- **Site In-charge / Volunteer**: see their own contribution on their home screen (small summary).

## User Stories

### Public
1. As a public viewer, I want the dashboard without signing in, so that I can see impact instantly (D50).
2. As a public viewer, I want big tiles for Meals Served, estimated kg and "% served within safe time", so that I get the story in seconds (D51).
3. As a public viewer, I want "estimate" shown next to kg, so that I'm not misled (D48).
4. As a public viewer, I want Today / This week / This winter chips, so that I can change the period.
5. As a public viewer, I want a one-line "what this means" under every chart, so that I understand it without jargon (D52).
6. As a public viewer, I want Hindi or English, so that I can read it.
7. As a public viewer, I want to see by area how much of the Headcount was fed, so that I know where the gap is.
8. As a public viewer, I want a funnel from listed to served and discarded, so that I see food saved and lost honestly.
9. As a public viewer, I want a 3D city map with hotspots where meals were served, so that impact feels real.
10. As a public viewer, I want hotspots tight to each area but never exact addresses, so that shelters stay safe (D27).
11. As a public viewer, I want to watch a recent meal's journey on the map from pickup area to Site area, with times and the food photo below, so that I see how it works.
12. As a public viewer, I want a calendar heatmap of meals per day across winter, so that I see festive peaks.
13. As a public viewer on a phone, I want the dashboard to load fast and work on a small screen, so that I can share it.
14. As a public viewer who prefers less motion, I want animations off when my device asks for reduced motion, so that it's comfortable (D57).

### Role views
15. As a Donor, I want my Meals Served, estimated kg and Listings this week, so that I see my contribution.
16. As a Donor, I want each of my Listings' outcome (delivered, served, discarded, with Reasons), so that I learn what works.
17. As an Org Admin, I want my Org's Meals Served per Site and Meal Service, so that I can report to funders.
18. As an Org Admin, I want Headcount vs Plates received per Site over time, so that I can plan.
19. As a Platform Admin, I want safety metrics: Verdict mix at listing, Unsafe/Expired accepted (with who and why), rejections at pickup and Site by Reason, discards by Reason, Site Outcome not recorded, so that I spot risks (D51).
20. As a Platform Admin, I want fairness by area (Plates per Headcount), so that I see if some areas are left out.
21. As a Platform Admin, I want to hide a journey from the public view, so that anything inappropriate comes down.
22. As a Site In-charge or Volunteer, I want a small summary of meals I helped serve, so that I feel part of it.

### Honesty and freshness
23. As anyone, I want only confirmed Deliveries counted, so that numbers are honest (D46).
24. As anyone, I want numbers to update within a minute of a Delivery, so that the demo shows live impact.
25. As anyone, I want "Served" to count only recorded Site Outcomes, so that "not recorded" is shown separately.

## Implementation Decisions

### Modules
- **Impact domain module** (pure):
  - `apply(stats, event) → stats delta` for `ListingConfirmed` (platesListed), `JobDelivered` (mealsServed, estimatedKg, platesDelivered, deliveredWithinSafeTime), `SiteOutcomeRecorded` (platesServed / platesDiscarded), discards (`JobDiscarded`, Donor discard). Scopes: city, area, Site, Meal Service, Donor, Org; periods: day + total.
  - `estimated_kg(job, listing, rules)` → share of the Donor's stated kg / litres by Plates when given, else Plates × 400 g (D48, D73, D86).
  - `hunger_gap(headcounts, stats)` → % fed per area per Meal Service (D92).
  - `journey(listing, job, audit)` → public-safe timeline: times, food photo key, Donor Type, areas; never Hand-over or Split Proof photos, names or addresses.
- **Aggregator** (Lambda on DynamoDB Streams of the core table, D46; idempotent by stream record / event id) writes the Stats table.
- **Public read API**: cached ~60 s (API Gateway cache or CloudFront); area-level only.
- **Map**: MapLibre with Amazon Location map style; 3D = pitched camera + extruded area hotspots (fill-extrusion or heatmap with small radius); hotspot = area centroid with a small jitter radius (config, ~300 m). Journey replay = animated line along the real road route pickup → Site with 300 m trimmed off each end (D109; falls back to the line between area centroids); time labels below.
- **Accessibility**: colour-blind-safe palette (dataviz guidance), text alternatives for each chart, `prefers-reduced-motion` disables replay and extrusion animation.

### Periods (config)
Today = IST date · This week = last 7 days · This winter = 1 Nov – 28 Feb.

### API (`docs/api.md` §11)
- `GET /public/impact?city=delhi&period=…` → tiles.
- `GET /public/impact/views/{view}` → `hunger-gap`, `meal-journey`, `funnel`, `live-map`, `festive-calendar`.
- `GET /impact/me` → role-scoped (Donor, Org, Site, Volunteer summary; Platform Admin: all + safety).
- `GET /admin/safety-metrics?period=` (added) · `POST /admin/journeys/{listingId}/hide` (added).

### Data (in `docs/data-model.md`)
- Stats adds scope `MEAL#<siteId>#<mealServiceId>` and fields `platesOutcomeNotRecorded`, `verdictCounts {safe, caution, unsafe}`, `unsafeAccepted`, `rejectionsByReason`, `discardsByReason`.
- Listing adds `journeyHidden` (Platform Admin).

## UI screens and states

Visual design follows the design document when it arrives; hero/winter styling (D57) only on the dashboard's top section, never behind numbers.

### Public dashboard
| State | Shows |
|---|---|
| Loading | Skeleton tiles |
| Normal | Tiles (Meals Served, estimated kg, % served within safe time), period chips, language toggle, 5 views each with "what this means" |
| No data for period | "No meals yet today" + switch to This winter |
| Stale | "Updated {time}" when cache is older than 2 min |
| Reduced motion | Static map and static journey timeline |
| Error | Friendly message + retry; last cached numbers if any |

### Live city map
| State | Shows |
|---|---|
| Normal | 3D tilted map, hotspots sized by Meals Served per area, tap → area total |
| Zoomed in too far | Hotspots stay area-level; no finer detail |
| No WebGL | 2D fallback with circles |

### Journey of a meal
| State | Shows |
|---|---|
| Playing | Animated dot pickup area → Site area; timeline steps light up |
| Done | Full timeline + food photo + Donor Type, areas, Plates, time to plate |
| None available | "A journey appears after the first delivery" |
| Hidden | Next most recent journey |

### Role views
| State | Shows |
|---|---|
| Donor | Own tiles + Listing outcomes list |
| Org Admin | Per Site / Meal Service table + trend |
| Platform Admin | All + safety metrics + fairness + hide journey |
| Empty | "Your first meal will show here" |

## Acceptance Criteria

1. **Given** a Job Handed Over but not confirmed, **then** Meals Served is unchanged; after confirmation it increases by the Job's actual Plates.
2. **Given** a Listing with 40 kg for 100 Plates and a delivered Job of 40 Plates, **then** estimated kg increases by 16; without a stated weight, by 16 (40 × 0.4).
3. **Given** a Delivery without Site Outcome, **then** the funnel shows it under "not recorded", not "served".
4. **Given** the public map at any zoom, **then** no point is closer than area level and no Volunteer position is returned.
5. **Given** a journey, **then** the public response has no Hand-over or Split Proof photo, no names, no addresses, and the route runs between area centres.
6. **Given** a journey hidden by the Platform Admin, **then** the public view shows the next one.
7. **Given** a Delivery confirmed, **then** public tiles reflect it within 60 s (cache).
8. **Given** the same stream record twice, **then** Stats change once.
9. **Given** a Donor, **then** `/impact/me` returns only their Listings' numbers.
10. **Given** a non-admin, **then** safety metrics are never returned (D51).
11. **Given** `prefers-reduced-motion`, **then** no map or journey animation runs.
12. All labels and "what this means" lines exist in Hindi and English.

## Testing Decisions

- Test behaviour at the seams, not internals.
- **Seam 1 — impact domain (TDD, pytest):** `apply` per event type and scope, `estimated_kg`, `hunger_gap`, `journey` redaction.
- **Seam 2 — API + aggregator integration (pytest, moto, Streams records as fixtures):** idempotency, role scoping, public redaction, cache headers, hide journey.
- **Frontend:** component tests for tiles, chips, each view's states, reduced motion, WebGL fallback; visual check of colour contrast.
- Prior art: earlier specs' table-driven domain tests.

## Out of Scope

- Shareable impact card (D49), extra analytics views, leaderboard, S3 + Athena export, QuickSight — Designed / excluded.
- CO₂ (D47).
- The Delivery and Site Outcome actions themselves (`jobs-tracking`).

## Further Notes

- **Privacy trade-off:** the journey line between area centres shows which areas food moved between, never streets or buildings; Sensitive Sites appear only as their area.
- **Assumption:** 300 m hotspot jitter is tight enough to feel local and loose enough to hide a building; in config.
- **Suggested ticket slices:** impact domain (`apply`, `estimated_kg`, `hunger_gap`, `journey`) · Streams aggregator + Stats · public API + cache · role / admin APIs + hide journey · tiles + chips + language UI · hunger gap + funnel + calendar charts · 3D map hotspots · journey replay · role views · safety metrics view.
