# Spec: Matching and Offers

Status: ready-for-agent
Labels: tier:built, matching-offers
Decisions: D3, D9, D10, D11, D21, D22, D23, D24, D34, D61, D74, D75, D82, D84, D87, D88, D92
Related docs: `docs/flow.md` §3.3, §5 · `docs/architecture.md` §4.5 · `docs/api.md` §5–6 · `docs/data-model.md` · `docs/specs/food-safety.md`

## Problem Statement

A Donor has 300 Plates of good food and a ticking Spoilage Clock. Dozens of night shelters and community kitchens in Delhi need food for their next meal, but the Donor doesn't know which ones, how many people each has, or which can be reached in time. Calling around takes too long, so food goes to whoever answers first, or to nobody. Big donations overwhelm one shelter while another nearby goes hungry. Shelters also need to know what they're getting and why it came to them, so they can say yes or no quickly.

## Solution

When a Listing is confirmed, matching filters Verified Sites (Diet, reheating, reachable before Safe-until), ranks them with a deterministic **Match Score**, and plans up to three **Shares** from each Site's **Need**. Each Share goes as an **Offer** to one Site, with Dishes, Plates, Verdict, Spoilage Clock, Expected Arrival and a **Match Reason** ("3.2 km, 80 waiting, 2 h to spare"). The Site In-charge accepts (all or fewer Plates) or rejects with a Reason within a **Reply Window** that shrinks as time runs low. Reject, timeout or partial accept send the remaining Plates back to matching. When no Site is left, the Donor chooses to keep trying or discard. On accept, Volunteers are alerted to Claim the Plates (`jobs-tracking` spec takes over).

No AI in ranking: the formula is in config and fully testable.

## Tier

| Part | Tier |
|---|---|
| Filter, Match Score, Match Reason | Built |
| Share planning (Need, Diet, Dish ratio, Indivisible Dish, min/max Share) | Built |
| Offer workflow: send, remind, accept / partial / reject / timeout, replan | Built |
| Listing state from Shares; Donor withdraw / reduce Plates | Built |
| No reachable Site → Donor keep trying / discard | Built |
| Top-up Offer for small remainders | Built |
| Headcount entry + reminder 2 h before each Meal Service | Built (screen in `site-ops` spec, D92) |
| Volunteer alerts on accept | Built (Claims in `jobs-tracking`, D88) |
| Reliability in score | Stubbed (fixed, weight 0) |
| Org Admin accepts on behalf (D78), cross-org re-match (D36), learned weights, geohash at scale | Designed |

## Personas

- **Site In-charge** (Sunita): receives Offers, decides.
- **Donor** (Rajesh): watches matching progress; decides when no Site is left; may withdraw or reduce Plates.
- **Org Admin**: sees Offers and outcomes for their Sites; notified of Decisions.
- **System**: matching domain, Offer timers (EventBridge Scheduler, ADR 0004), Amazon Location routes.

## User Stories

### Matching
1. As a Donor, I want matching to start the moment I confirm, so that no time is lost.
2. As a Donor, I want to see "Finding Sites…" and then each Share's progress, so that I know what's happening.
3. As a Site In-charge, I want Offers only when my Site can take the food (Diet, reheating, reachable in time), so that I'm not asked about food I must refuse.
4. As a Site In-charge of a veg-only or Jain Site, I want Offers holding only the Dishes we can serve, so that we still get the rest of the meal.
5. As a Site In-charge, I want Sites with more Need ranked higher, so that food goes where people are waiting.
6. As a Site In-charge of a Site that got little food this week, I want a fairness boost, so that the same Sites don't always win.
7. As a Site In-charge, I want a Match Reason on each Offer, so that I understand why it came to us.
8. As a Site In-charge, I want an Offer marked Caution when the food may arrive late for serving, so that I decide knowingly.
9. As the team, I want the score formula and weights in config, so that tuning is a data edit and every result is reproducible.
10. As a Site In-charge who forgot the Headcount for a Meal Service, I want matching to estimate our Need from capacity, so that we still get Offers, and a reminder 2 h before it starts (D92).

### Splitting
11. As a Donor with 300 Plates, I want the food split across up to three Sites by Need, so that no Site gets more than it can serve.
12. As a Site In-charge, I want every Share to be a full meal (rice + dal + sabzi), so that people get a proper plate.
13. As a Donor, I want a Listing under 40 Plates never split, so that small donations make one trip.
14. As a Site In-charge, I want no Share under 20 Plates, so that a Volunteer's trip is worth it.
15. As a Donor, I want an Indivisible Dish to go to every Site by Plate ratio, so that everyone gets some kheer.
16. As a Site In-charge, I want a small leftover offered to us as a Top-up if we already accepted, so that it isn't wasted.

### Offers and Decisions
17. As a Site In-charge, I want an in-app and email alert for a new Offer, so that I don't miss it.
18. As a Site In-charge, I want the Offer to show Dishes, Plates, photos, Verdict + Reasons, Spoilage Clock, Expected Arrival and a Reply Window countdown, so that I can decide in seconds.
19. As a Site In-charge, I want a reminder halfway through the Reply Window, so that a busy moment doesn't lose us food.
20. As a Site In-charge, I want to accept fewer Plates than offered, so that we take only what we can serve.
21. As a Site In-charge, I want to reject with a quick Reason, so that the food moves on fast.
22. As a Site In-charge, I want a clear "already offered elsewhere" when I answer late, so that I'm not confused.
23. As a Site In-charge, I want to cancel an accepted Share before pickup with a Reason, so that plans can change honestly.
24. As a Site In-charge, I want a shorter Reply Window when Safe-until is near, so that food isn't stuck waiting on us.
25. As everyone on the Listing, I want to be notified of each accept, reject, timeout and cancel, so that nobody is surprised (D61).
26. As a Site In-charge, accepting Unsafe or Expired food must need "I accept" + Reason, so that it's deliberate (D10).

### When things go wrong
27. As a Donor, I want rejected, timed-out and cancelled Plates replanned automatically, so that I don't restart.
28. As a Donor, when no Site is left, I want to choose "Keep trying" or "Discard remaining Plates", so that I stay in control and nothing is blocked.
29. As a Donor, I want "Keep trying" to skip Sites that already rejected, so that they aren't asked again.
30. As a Donor, I want to reduce Plates after confirming, so that Shares shrink if I counted wrong (D75).
31. As a Donor, I want to withdraw before any pickup, so that open Offers are pulled and Sites notified.
32. As a Site In-charge, I want a withdrawn Offer to disappear with a notice, so that I don't act on it.
33. As a Donor and Site In-charge, I want a Caution alert if, after a Volunteer is assigned, the Expected Arrival slips past the serve buffer, so that we can react.

### Records
34. As a Platform Admin, I want every Offer, Decision, timeout and replan in the Audit Log with the Match Score inputs, so that matching is explainable later.
35. As an Org Admin, I want to see Offers and outcomes for my Sites, so that I know how my team responds.

## Implementation Decisions

### Modules
- **Matching domain module** (pure, no AWS):
  - `candidates(listing, assessment, sites, travel, now, rules)` → Sites passing the filter (Verified, active, not paused, Diet allows at least one Dish, reheating if needed, arrival before Safe-until, within the current radius), each with the target Meal Service and its Need (or estimated Need), expected arrival, Caution flag (late for serving, or outside meal times, D92) and score factors.
  - `score(candidates, rules)` → Match Score per Site (factors scaled 0–1 across candidates, weights from config) + Match Reason codes.
  - `plan_shares(listing, ranked, plates_to_place, rules)` → up to 3 Shares: Site, Plates, Dishes with amounts (divisible by Plate ratio, Indivisible to every Share, Diet-restricted Dishes only to allowed Sites), Caution flag. Applies min 20 / never split under 40 / remainder → Top-up or Donor decides.
  - `reply_window(now, safe_until, rules)` → min(10 min, 15 % of time left), floor 3 min.
  - `listing_state(shares, jobs, discarded_plates)` → Listing state per D75.
- **Share lifecycle** (pure): allowed transitions Offered → Accepted / Rejected / Timed Out / Withdrawn; Accepted → Completed / Cancelled. Invalid → `INVALID_TRANSITION`.
- **Travel adapter** (Amazon Location Routes): route time car / scooter; one matrix call per planning round; cached per Listing for 10 min.
- **Share workflow** (superseded by ADR 0004: two one-time EventBridge Scheduler schedules per Share, REMIND and TIMEOUT; accept/reject come via REST) — original design: (Step Functions Standard, one per Share): send Offer → wait for callback token or Reply Window timeout, with a reminder at half → accept: create Jobs, emit `ShareAccepted` · reject / timeout: emit event, call replan · partial accept: emit `ShareAccepted`, replan the rest.
- **Replan handler**: reloads the Listing, computes Plates still unplaced, excludes Sites that rejected or timed out on this Listing, runs `candidates → score → plan_shares`, starts new workflows. Empty → `MATCHING_EXHAUSTED` to the Donor.
- **Accept handler**: conditional write `state = OFFERED AND version = n`; in the same transaction writes the Audit entry; validates `plates ≤ offered`, Decision rules (`food-safety`).
- **On accept**: no Jobs yet; the Share's Plates become unclaimed and `ShareAccepted` triggers Volunteer alerts. Volunteers Claim Plates (D88, `jobs-tracking` spec).
- **Expected Arrival recompute** (used by `jobs-tracking`): on assignment and at most every 2 min from location updates; crossing Safe-until − 30 min emits a Caution `ClockAlert`-style notice once.

### Config (`match_rules` file, versioned)
Weights (35/25/20/10/10/0) · start radius 10 km · serve buffer 30 min · pickup estimate 15 min · min Share 20 · never split under 40 · max Shares 3 · reply window 10 min / 15 % / floor 3 min · estimated Need factor 0.7 · fairness window 7 days · capacity per vehicle · Headcount reminder 2 h before each Meal Service.

### API (as `docs/api.md` §5)
- `GET /sites/{siteId}/offers?state=OFFERED`, `POST /shares/{id}/accept` (Decision + optional `plates`), `/reject`, `/cancel`.
- `GET /listings/{id}` includes Shares with state, Site area (exact address only per D27), Plates, Caution.
- `POST /listings/{id}/remainder` `{ action: KEEP_TRYING | DISCARD, reason }` — Donor's choice when exhausted or a small remainder has no Top-up taker (already in `docs/api.md`).
- `POST /listings/{id}/withdraw`, `PATCH /listings/{id}` `{ plates }` (lower only) — pull or shrink open Offers.
- WebSocket: `offer.new`, `offer.reminder`, `offer.closed`, `share.stateChanged`, `matching.exhausted`.

### Events (D84)
`ShareOffered`, `ShareAccepted`, `ShareRejected`, `ShareTimedOut`, `ShareCancelled`, `ShareWithdrawn`, `MatchingExhausted`. The Notifier fans out per D61.

### Data (in `docs/data-model.md`)
- Share stores Plates offered / accepted, Dishes with amounts, Match Score, factor values, Match Reason codes, Caution, `replyBy`, `rulesVersion` of the match config.
- Listing stores `excludedSiteIds` (rejected / timed out) and `discardedPlates`.

## UI screens and states

Visual design follows the design document when it arrives; this is the content and state outline.

### Donor: matching progress (Listing detail)
| State | Shows |
|---|---|
| Finding Sites | Spinner, Spoilage Clock |
| Offered | Each Share: Site area, Plates, Reply Window countdown |
| Partly Matched | Accepted Shares ✓, others pending; "x of y Plates placed" |
| Matched | All Plates placed; Jobs progress (from `jobs-tracking`) |
| Replanning | "Site said no — finding another" with Reason |
| Exhausted | "No Site can take {n} Plates now" + Keep trying / Discard (Reason) |
| Withdrawn | Banner, Offers pulled |
| Error | Retry |

### Site In-charge: Offer inbox and detail
| State | Shows |
|---|---|
| Empty | "No Offers now" + next Meal Service's Headcount (or prompt to enter it) |
| New Offer | Card with Plates, Dishes, Verdict badge, Spoilage Clock, Reply Window countdown |
| Detail | Photos, Dishes + amounts, Verdict + Reasons, Safe-until, Expected Arrival, Match Reason, Caution note |
| Accepting | Plates stepper (≤ offered), Decision sheet |
| Accepted | "Finding a Volunteer"; Cancel (with Reason) until pickup |
| Rejected | Confirmation |
| Late / taken | "Already offered elsewhere" |
| Withdrawn | "Donor withdrew this Offer" |
| Reminder | Highlighted card, sound/vibration |

## Acceptance Criteria

1. **Given** 300 Plates, Sites A (Need 80), B (150), C (200) all reachable, **then** at most 3 Shares are planned, none above its Site's Need, none under 20, summing to ≤ 300 Plates.
2. **Given** a Listing of 35 Plates, **then** exactly one Share is planned.
3. **Given** a veg-only Site and Dishes dal, rice, chicken, **then** that Site's Share has no chicken; chicken is planned only to Sites allowing non-veg.
4. **Given** an Indivisible kheer and Shares of 150 and 50, **then** both Shares include kheer at 75 % / 25 %.
5. **Given** a Site with no Headcount for the target Meal Service and capacity 100, **then** its Need is 70 − Plates received for it, and the Match Reason says estimated.
6. **Given** arrival after Safe-until − 30 min but before Safe-until, **then** the Site stays a candidate, marked Caution, ranked below equal non-Caution Sites.
7. **Given** arrival after Safe-until, **then** the Site is excluded.
8. **Given** Safe-until 40 min away, **then** the Reply Window is 6 min; given 10 min away, it is 3 min.
9. **Given** an Offer with no reply at half the window, **then** one reminder is sent; at the end the Share is Timed Out and its Plates replanned to another Site.
10. **Given** two accepts on one Share, **then** one succeeds and the other gets `409 SHARE_NOT_OFFERED`.
11. **Given** a partial accept of 100 of 150 Plates, **then** the Share is Accepted with 100, and 50 Plates are replanned (or Top-up if under 20).
12. **Given** a Site rejected a Listing's Share, **then** no later Share of that Listing goes to that Site.
13. **Given** no candidate Site remains, **then** the Donor gets Keep trying / Discard; Discard needs a Reason and moves those Plates to discarded.
14. **Given** the Donor withdraws, **then** all Offered Shares become Withdrawn, Sites see "Donor withdrew", and no Job is created.
15. **Given** an accepted Share of 150 Plates, **then** no Job exists yet, 150 Plates are unclaimed, and Available Volunteers of the Site's Organization are alerted (D88).
16. **Given** the same inputs and config, **then** the plan and scores are identical every run.
17. Every Offer, Decision, timeout and replan is in the Audit Log with Match Score factors and config version.

## Testing Decisions

- Test behaviour at the seams, not internals.
- **Seam 1 — matching domain (TDD, pytest):** `candidates`, `score`, `plan_shares`, `reply_window`, `listing_state`, Share transitions. Table-driven cases from the acceptance criteria plus: ties, all Sites Caution, one Site only, Indivisible + Diet together, remainder exactly 20, Need 0.
- **Seam 2 — API + workflow integration (pytest, moto, fake travel adapter):** accept / partial / reject / cancel / withdraw handlers, conditional write race, replan exclusions, exhausted flow. Offer timer schedules checked with CDK assertions; timer paths run with a fake scheduler calling the same handlers (ADR 0004).
- **Frontend:** component tests for Offer inbox / detail states and Donor progress states (fake timers for Reply Window).
- Prior art: `food-safety` domain tests (table-driven, fixed `now`, test config copy).

## Out of Scope

- Volunteer alerts, assignment, pickup, tracking, delivery (`jobs-tracking`).
- Headcount screen and Org Admin views (`site-ops`).
- Notification channels and templates (`notifications`).
- Org Admin accept on behalf (D78), cross-org re-match (D36), late-volunteer reassign (D37), learned weights (D9), geohash indexing — Designed.

## Further Notes

- **Assumptions:** pickup estimate 15 min is our guess, in config. Amazon Location scooter routing in Delhi still to verify.
- **Risk:** estimated Need (capacity × 0.7) may over-send to a Site that is actually full; Site In-charge can accept fewer Plates.
- **Suggested ticket slices:** `candidates` + filter · `score` + Match Reason · `plan_shares` (Need, Diet, ratio, Indivisible, limits) · Share lifecycle + `listing_state` · travel adapter · Share workflow + reminder + timeout · accept / reject / cancel handlers · replan + exhausted + Donor choice · withdraw / reduce Plates · Offer inbox UI · Donor progress UI.
