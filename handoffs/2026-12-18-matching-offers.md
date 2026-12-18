# Handoff 2026-12-18: site-ops 01, matching-offers 01–07, food-safety 04

## Status
- Done on `main` (not pushed): site-ops 01; matching-offers 01–07; food-safety 04 closed.
- Tests: backend 815, infra 52, frontend 170 pass; ruff clean; `cdk synth` and `npm run build` pass.
- Decisions: D101 (Meal Service build details), D102 (matching build details), ADR 0004 (Offer timers on EventBridge Scheduler instead of a Step Functions workflow per Share).

## What exists now
- Domain: `domain/meal_service.py` (`meal_service_at`, `need`, `target_meal_service`, `pause_until`, `is_paused`, validation), `domain/matching.py` (`candidates`, `score`, `plan_shares`, `reply_window`, Share transitions, `listing_state`). Rules in `config/match_rules_v1.json`.
- Adapters: `travel.py` (Amazon Location Routes v2 matrix, 10 min cache, straight-line fallback, `FakeTravel` locally), `matching_store.py`, `offer_scheduler.py`.
- Service `services/matching.py`: planning round on `ListingConfirmed`, inbox, accept (first wins), reject, cancel, Offer timers (reminder/timeout), replan (+ Top-up), Donor remainder choice, withdraw, lower Plates, Donor Share view.
- API: `GET /sites/{siteId}/offers`, `POST /shares/{id}/accept|reject|cancel`, `POST /listings/{id}/remainder|withdraw`, `PATCH /listings/{id} {plates}` on a confirmed Listing, `GET /listings/{id}` returns `shares` to the Donor.
- Infra (`ApiStack._matching`): Matching consumer (EventBridge rule), Offers Lambda, OfferTimer Lambda + schedule group + role, `geo-routes:CalculateRouteMatrix`.
- Frontend: `/offers` inbox (detail, partial accept, reject, reply countdown, reminder highlight), Donor `MatchingProgress` + `RemainderSheet` on `/list/:listingId` after confirm. Both poll every 5 s.

## Needs the user's OK
- Push to GitHub; deploy (new Lambdas, Scheduler group, Routes v2 calls cost money).
- Verify on first deploy: Routes v2 available in `ap-south-1`; scooter routing quality in Delhi.

## Known gaps / risks
- Pushes `offer.new`, `offer.reminder`, `matching.exhausted`, `share.stateChanged` wait for the Notifier (notifications spec); events are emitted.
- Replan runs inline after each decision; a crash right after the commit leaves Plates unplaced until the next decision on that Listing.
- Seeded Sites have no Meal Services yet (site-ops 06): every Offer is Caution "outside meal times" and Need is estimated until then.
- No Cancel button for an accepted Share in the UI (API only); withdraw is refused once Plates are claimed (jobs-tracking adds partial withdraw).
- jobs-tracking must call `services.matching.cancel_clock` when the last Job ends and the Listing closes.

## Next
1. site-ops 06 (seed Meal Services + Headcounts) so the demo matches real meal times.
2. jobs-tracking 01 → 02 (Claims on accepted Shares, `platesUnclaimed`, GSI4).
3. notifications 01 → 02 (Notifier for the pushes above).
