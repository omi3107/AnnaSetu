# Handoff 2026-12-19: impact-dashboard 01–07

## Status
- Done on `main` (not pushed): impact-dashboard 01–07 (7/7). Built tickets: 57/61.
- Decision: D108 (impact build details). No new ADR (aggregator follows ADR 0001 bus pattern).
- Checks: backend 1335 passed, ruff clean; infra 78 passed, cdk synth ok; frontend 286 passed, build ok.

## What was added
- Domain `domain/impact.py` + `config/impact_rules_v1.json`: `deltas`/`apply` per event and scope (city, area, Site, Meal Service, Donor, Org, `VOL#`), `estimated_kg`, `hunger_gap`, `hotspots` (≤ 300 m stable jitter), `journey` (public-safe), periods (Today IST / 7 days / winter 1 Nov–28 Feb), 18 Delhi area centres.
- `adapters/stats_store.py`: one transaction per event (ADDs + `EVT#` marker + journey index) → exactly once.
- `services/impact.py`; Lambdas: `ImpactAggregator` (bus rule on 6 events), `PublicImpact` (no auth: `/public/impact`, `/public/impact/views/{view}`, 60 s cache), `Impact` (signed in: `/impact/me`, `/admin/safety-metrics`, `POST /admin/journeys/{listingId}/hide`). Permissions: `JOURNEY_HIDE`; `IMPACT_VIEW` now includes Volunteer.
- Frontend `features/impact-dashboard`: public page (tiles, chips, hi/en, stale/empty/error), hunger gap / funnel / calendar charts (default dataviz palette, tables as text alternatives), 3D MapLibre fill-extrusion hotspots (2D SVG fallback, reduced motion = no camera ease), Journey replay (animated dot + timeline, static with reduced motion, admin hide), `/impact/me` per role (nav "My impact"), safety metrics (admin), weekly `ImpactSummary` on Org overview + Site home.

## Needs the user's OK / action
- Push; deploy (new: 3 Lambdas, 1 bus rule, routes; uses the existing Stats table). Set `VITE_MAP_STYLE_URL` to the Amazon Location style for the 3D map.
- Infra change: REST integrations now use one invoke permission per Lambda for the whole API, none for console test-invoke (was 517 resources > 500 cap; now 431). Low risk, but you may want to know.

## Known gaps / risks
- Api stack at 431/500 resources: put the next features' Lambdas/routes in a new stack.
- Stats only fill from events after deploy; seed has no historical Deliveries, so the dashboard starts empty until the demo runs (or add a seeded history later).
- Journey route is a straight line between area centres (no Amazon Location route call).
- Hide of a journey and new deliveries show within ~60 s (cache).
- Safety metrics are counts; per-accept "who and why" is in the Audit Log only.
- Infra ruff flags 3 long lines in older test files (`test_jobs_infra.py`, `test_matching_infra.py`), untouched.
- Real AWS untested (moto/fakes only); visual check of the 3D map and contrast not done in a browser.

## Next
1. User: push + deploy; set map style URL; seed with `--demo-date`.
2. Still open: notifications 04 (pywebpush + VAPID), jobs-tracking 05 (simulator sign-in), speak-to-list 07 / accounts-roles 07 (real-AWS pass).
3. Optional: browser check of the dashboard on phone + desktop; seeded impact history for the demo.
