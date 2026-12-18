# Spec: Site operations

Status: ready-for-agent
Labels: tier:built, site-ops
Decisions: D3, D11, D21, D24, D27, D34, D46, D61, D62, D76, D82, D87, D92
Related docs: `docs/personas.md` §2.2, §2.4 · `docs/api.md` §6, §12 · `docs/data-model.md` (Site, Headcount) · `docs/specs/matching-offers.md`

## Problem Statement

Matching is only as good as what it knows about each Site: how many people it will feed at its next meal, what it can serve, and whether it can take food right now. Night shelters' numbers change with the cold; community kitchens serve lunch and dinner to different crowds. Site In-charges share one phone and have little time, so updating must take seconds. Org Admins run several Sites and need one place to see which Sites are fed, which are waiting, and where Volunteers are, and to step in when a Site In-charge can't.

## Solution

Each Site has **Meal Services** (e.g. Dinner 19:00–01:00). The Site In-charge enters the **Headcount** for each Meal Service in a couple of taps (reminded 2 h before it starts); **Need** = Headcount − Plates received for it, and matching targets the Meal Service the food can reach. A **Pause Offers** switch stops Offers when the kitchen is full or closed, and resumes by itself. The Org Admin gets one **overview** of their Sites, Volunteers, active Jobs and alerts, and can enter Headcount or pause Offers for any of their Sites.

## Tier

| Part | Tier |
|---|---|
| Meal Services on Sites (seeded; Org Admin can edit) | Built |
| Headcount per Meal Service + reminders | Built |
| Need calculation + counting Deliveries to a Meal Service | Built |
| Pause Offers (auto-resume) | Built |
| Site settings (storage; Org Admin: Diets, reheating, Sensitive, address) | Built |
| Org Admin overview + act on own Sites | Built (minimal) |
| Create Sites, invite / remove members, member list management | Designed (seeded, D62) |

## Personas

- **Site In-charge** (Sunita): updates Headcount, pauses Offers, sees what's coming.
- **Org Admin** (Farah): oversees all own Sites and Volunteers; fills gaps.
- **System**: matching reads Need and pause state; Delivery updates Plates received.

## User Stories

### Meal Services and Headcount
1. As a Site In-charge, I want to see my Site's Meal Services for today with their Headcount and Need, so that I know where we stand.
2. As a Site In-charge, I want to set the Headcount for a Meal Service with a number stepper, so that it takes seconds on a shared phone.
3. As a Site In-charge, I want to copy yesterday's Headcount with one tap, so that a similar night is instant.
4. As a Site In-charge, I want a reminder 2 h before a Meal Service if I haven't entered its Headcount, so that matching uses real numbers.
5. As a Site In-charge, I want to change the Headcount during the evening, so that a cold night's rush is reflected.
6. As a Site In-charge, I want Need to drop as Deliveries are confirmed, so that we don't get more than we need.
7. As a Site In-charge, I want to see when matching used an estimated Need for us, so that I know to enter the real number.
8. As a Site In-charge of a night shelter, I want a 00:30 Delivery to count for tonight's Dinner, so that numbers make sense.
9. As a community kitchen's Site In-charge, I want Lunch and Dinner tracked separately, so that each meal gets the right food (D3).

### Pause and settings
10. As a Site In-charge, I want to pause Offers when the kitchen is full or closed, so that Donors' time isn't wasted.
11. As a Site In-charge, I want a pause to end by itself at the next Meal Service day, so that I don't forget to turn it back on.
12. As a Site In-charge, I want to set how many Plates we can store, so that we aren't sent more than fits.
13. As an Org Admin, I want to edit a Site's Meal Services, Diets, reheating, Sensitive flag and address, so that matching filters correctly (D21).
14. As an Org Admin, I want only Org Admins able to change the Sensitive flag and address, so that a shared phone can't expose a women's shelter (D27).
15. As the team, I want every Site setting and Headcount change in the Audit Log, so that matching results can be explained.

### Org Admin overview
16. As an Org Admin, I want one screen listing my Sites with the next Meal Service, Headcount, Need, paused state and pending Offers, so that I see gaps fast.
17. As an Org Admin, I want to see my Volunteers as Available or on a Job, so that I know who can help.
18. As an Org Admin, I want my Org's active Jobs on a map (D27), so that I can support them.
19. As an Org Admin, I want a feed of escalations and Decisions for my Sites, so that I can step in.
20. As an Org Admin, I want to enter Headcount or pause Offers for any of my Sites, so that a Site without its In-charge still works.
21. As an Org Admin, I want my Org's Impact (Meals Served, estimated kg), so that I can report to funders (D46).
22. As an Org Admin on a desktop by day and a phone at night, I want the overview to work on both, so that I can use it anywhere.

## Implementation Decisions

### Modules
- **Meal Service domain module** (pure):
  - `meal_service_at(site, t)` → the Meal Service (and its date) in progress at `t`, else the next to start. Handles windows crossing midnight; date = the day the window starts.
  - `need(site, meal_service, date, headcounts, rules)` → `{need, estimated}`; Headcount − Plates received, or capacity × 0.7 − Plates received when missing.
  - `target_meal_service(site, expected_arrival, safe_until, rules)` → in progress at arrival, else next starting before Safe-until − 30 min, else none (Caution "outside meal times").
  - `is_paused(site, now)`.
- **Delivery counter**: on `JobDelivered`, adds actual Plates to the Headcount record of `meal_service_at(site, deliveredAt)` (creates the record with estimated flag if no Headcount yet). Idempotent on `eventId`.
- **Reminder scheduler**: daily job creates one-time schedules 2 h before each Site's Meal Services; the reminder checks whether Headcount is set before notifying (in-app only, D90).
- **Org overview read model**: one query per Org (Sites, today's Headcounts, open Shares, Volunteers, active Jobs, latest alerts); cached 15 s.
- **Permissions**: field-level rules per role for `PATCH /sites/{id}` via the role access table (`accounts-roles`).

### API
- `GET /sites/{siteId}` (incl. Meal Services, today's Headcount and Need per service, pause state).
- `PUT /sites/{siteId}/headcount/{date}/{mealServiceId} { headcount }`.
- `POST /sites/{siteId}/pause { paused, reason? }`.
- `PATCH /sites/{siteId}` (field rules per role).
- `GET /orgs/{orgId}/overview` (as `docs/api.md` §12, now with Meal Services and Need).
- Events: `HeadcountSet`, `SiteSettingsChanged`, `SitePaused`, `SiteResumed` (for Audit + matching cache).

### Data (in `docs/data-model.md`)
- Site: `mealServices`, `offersPausedUntil`.
- Headcount: key `HC#<date>#<mealServiceId>`, fields `headcount?`, `platesReceived`, `estimated`.

### Seed (D62, assumption)
Night shelters: Dinner 19:00–01:00. Community kitchens: Lunch 12:00–15:00, Dinner 19:00–22:00. Headcount seeded for the demo evening on some Sites, left empty on one to show estimated Need.

## UI screens and states

Visual design follows the design document when it arrives; this is the content and state outline.

### Site In-charge: Site home
| State | Shows |
|---|---|
| Normal | Today's Meal Services: Headcount, received, Need; next service highlighted; pending Offers count; incoming Jobs |
| Headcount missing | "Enter Headcount for Dinner" prompt; "Same as yesterday ({n})" button |
| Estimated | Badge "Estimated from capacity" |
| Paused | Banner "Offers paused until {time}" + Resume |
| Saving | Inline spinner on the stepper |
| Error | Retry; value kept |
| Offline | Last known numbers + "can't update offline" |

### Site settings
| State | Shows |
|---|---|
| Site In-charge | Storage Plates; read-only view of other fields |
| Org Admin | Meal Services editor (add / remove / times), Diets, reheating, Sensitive, address (search + pin) |
| Invalid | Overlapping Meal Services, end equal to start → inline error |

### Org Admin overview
| State | Shows |
|---|---|
| Normal | Sites table/cards (next Meal Service, Headcount, Need, paused, pending Offers); Volunteers (Available / on Job); map of active Jobs; alerts + Decisions feed; Impact summary |
| Gaps | Sites with missing Headcount or unanswered Offers highlighted |
| Acting for Site | Headcount stepper / Pause, labelled "on behalf of {Site}" |
| Empty | No Sites (shouldn't happen in demo) |
| Error | Retry |

## Acceptance Criteria

1. **Given** Dinner 19:00–01:00 and a Delivery confirmed at 00:30 on 19 Dec, **then** its Plates count for Dinner of 18 Dec.
2. **Given** Lunch 12:00–15:00 and Dinner 19:00–22:00, a Delivery at 16:30 counts for Dinner of that day.
3. **Given** Headcount 80 for Dinner and 30 Plates delivered, **then** Need is 50.
4. **Given** no Headcount and capacity 100, **then** Need is 70 − Plates received, flagged estimated.
5. **Given** food arriving at 16:00 with Safe-until 18:00 and only Dinner 19:00–01:00, **then** the Site stays a candidate marked Caution "outside meal times".
6. **Given** a Site paused, **then** matching never offers to it until the pause ends; at the next Meal Service day it resumes automatically.
7. **Given** no Headcount 2 h before a Meal Service, **then** one in-app reminder is sent to the Site In-charge; none if Headcount was already set.
8. **Given** a Site In-charge tries to change the Sensitive flag, **then** `403`.
9. **Given** an Org Admin sets Headcount for one of their Sites, **then** it's saved and the Audit Log says "on behalf of Site".
10. **Given** overlapping Meal Services, **then** `400 VALIDATION`.
11. **Given** the same `JobDelivered` event twice, **then** Plates received increases once.
12. The Org Admin overview shows only their own Sites, Volunteers and Jobs (D27).

## Testing Decisions

- Test behaviour at the seams, not internals.
- **Seam 1 — Meal Service domain (TDD, pytest):** `meal_service_at` (inside, between, midnight-crossing, last service of the day), `need` (set / missing / zero / over-delivered → 0), `target_meal_service`, `is_paused`.
- **Seam 2 — API integration (pytest, moto):** Headcount put, pause / resume, field-level permissions, Delivery counter idempotency, reminder scheduling and skip, overview scoping.
- **Frontend:** Site home, settings and overview states.
- Prior art: earlier specs' table-driven domain tests.

## Out of Scope

- Offers inbox and decisions (`matching-offers`); delivery confirmation (`jobs-tracking`).
- Creating Sites, inviting or removing members, Organization registration (D13) — Designed.
- Impact views beyond the Org summary (`impact-dashboard`).

## Further Notes

- **Seed Meal Service times (kept as seed data, user's call):** night shelters Dinner 19:00–01:00; community kitchens Lunch 12:00–15:00, Dinner 19:00–22:00. A web check (18 Dec 2026) found shorter real windows: a DUSIB shelter caretaker quoted dinner 19:00–21:00 (a 2016 news report) and Atal Canteens serve dinner 18:00–21:30 (revised Apr 2026). The longer seed Dinner window keeps the late-evening demo story; real Sites set their own times.
- **Risk:** Need < 0 if more food arrives than the Headcount; shown as 0, extra Plates still counted in Impact.
- **Suggested ticket slices:** Meal Service domain (`meal_service_at`, `need`, `target_meal_service`) · Headcount + pause + Site settings API · Delivery counter · Headcount reminders · Site home UI · Site settings UI · Org overview API + UI · seed Meal Services.
