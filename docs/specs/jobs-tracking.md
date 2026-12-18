# Spec: Jobs and Live Tracking

Status: ready-for-agent
Labels: tier:built, jobs-tracking
Decisions: D6, D10, D20, D25, D27, D34, D39, D46, D61, D74, D75, D79, D84, D85, D87, D88, D89
Related docs: `docs/flow.md` §3.4–3.6 · `docs/architecture.md` §4.6 · `docs/api.md` §7–9 · `docs/data-model.md` (Share, Job) · `docs/specs/food-safety.md` · `docs/specs/matching-offers.md`

## Problem Statement

A Site has said yes to 150 Plates. Now someone has to carry the food, safely, before Safe-until. Volunteers don't know which pickups need them, how much they can take, or where a women's shelter is (and shouldn't, until they commit). Donors don't know when someone will arrive. Site In-charges don't know when food will reach them. At the pickup nobody checks the food consistently, and when one handi of kheer must go to two shelters, nobody can prove it was divided fairly. Without a confirmed delivery, nobody knows how many people were actually fed.

## Solution

Available Volunteers of the Site's Organization get an alert for each accepted Share with unclaimed Plates. A Volunteer **Claims** the Plates they can carry (prefilled from their profile, min 10) and gets a **Job**; the exact Site address appears only then. They tap **Start trip**; **Live Tracking** shows them to the Donor on the way to pickup and to the Site In-charge on the way to the Site. At pickup they fill the **Pickup Checklist**, judge the Holding State (which may shorten Safe-until), count Plates, and make a Decision. The first Volunteer to arrive at a Listing with an **Indivisible Dish** divides it by Plate ratio and uploads **Split Proof**. At the Site they record a **Hand-over** with a photo; the Site In-charge confirms **Delivery** (this counts as Meals Served) and later records the **Site Outcome**.

## Tier

| Part | Tier |
|---|---|
| Volunteer alerts, open Shares list, Claim, release (drop-out) | Built |
| Hygiene training gate before first Claim | Stubbed (one screen + flag, D20) |
| Availability toggle | Built (D25) |
| Start trip, Live Tracking, role-based map (D27) | Built |
| Simulator through the same positions API | Built (D39) |
| Pickup Checklist + Reassessment + Decision | Built |
| Split Proof for Indivisible Dish | Built (required demo beat, D79) |
| Hand-over, Delivery Decision, Site Outcome + reminders | Built |
| Expected Arrival recompute + Caution alert | Built (rule in D87) |
| Hand-over not confirmed: one reminder | Built; Org Admin / Platform Admin steps Designed |
| No Volunteer: Org Admin step, cross-org re-match (D36), late-volunteer reassign (D37), re-route on Site rejection | Designed |

## Personas

- **Volunteer** (Arjun): Claims, travels, checks, divides, hands over.
- **Donor** (Rajesh): watches the Volunteer approach; hands food over.
- **Site In-charge** (Sunita): watches the Volunteer arrive; confirms Delivery; records Site Outcome.
- **Org Admin** (Farah): sees active Jobs of their Org on the map; notified of Split Proof failures and Decisions.
- **Platform Admin**: sees everything for support; notified when Expired food is accepted.

## User Stories

### Finding and claiming
1. As a Volunteer, I want an Availability toggle, so that I only get alerts when I'm on duty.
2. As an Available Volunteer, I want an alert when a Share near me needs carrying, so that I can help fast.
3. As a Volunteer, I want a list of open Shares with area names, unclaimed Plates, distance and Spoilage Clock, so that I pick one I can reach.
4. As a Volunteer, I want the exact address of a Sensitive Site hidden until I Claim, so that vulnerable people stay protected (D27).
5. As a Volunteer, I want to Claim the number of Plates I can carry, prefilled from my profile, so that I take only what I can manage (D88).
6. As a Volunteer, I want a clear message if someone else took the Plates first, so that I'm not confused.
7. As a Volunteer, I want a Claim of at least 10 Plates unless fewer are left, so that trips are worth it.
8. As a new Volunteer, I want a short hygiene training before my first Claim, so that I handle food safely (D20).
9. As a Volunteer, I want to drop out of a Job with a Reason, so that my Plates go back to others quickly.
10. As a Site In-charge, I want to see how many Plates are claimed and by how many Volunteers, so that I know what's coming.
11. As a Volunteer, I want re-alerts to stop once the Share is fully claimed, so that I'm not pinged for nothing.

### Travelling
12. As a Volunteer, I want a "Start trip" button, so that I'm tracked only once I've actually left.
13. As a Volunteer, I want my location shared only while on a Job, and stopped automatically at Hand-over, so that my privacy is respected.
14. As a Volunteer, I want the screen kept awake while tracking, so that my position keeps updating.
15. As a Volunteer, I want navigation to pickup and Site in my maps app, so that I don't get lost.
16. As a Donor, I want to see the Volunteer approaching on the pickup leg, so that I have the food ready.
17. As a Site In-charge, I want to see the Volunteer on the delivery leg with Expected Arrival, so that I'm ready to receive.
18. As a Donor and Site In-charge, I want a Caution alert if the Expected Arrival slips past the serve buffer, so that we can react (D87).
19. As an Org Admin, I want my Org's active Jobs on a map, so that I can support Volunteers.
20. As the team, I want a simulator that moves seeded Volunteers along real routes through the same API, so that the demo shows live movement honestly (D39).

### Pickup
21. As a Volunteer, I want a short Pickup Checklist (5 Yes/No + Holding State + Plates), so that checking is quick and consistent.
22. As a Volunteer, I want a "No" to show Caution with a Reason but let me still decide, so that I'm trusted, not blocked.
23. As a Volunteer, I want my Holding State judgement to update Safe-until if needed, so that the clock is honest (D85).
24. As a Volunteer, I want to record fewer Plates than claimed, so that the Site knows the real amount.
25. As a Volunteer, I want to reject the food at pickup with a Reason, so that unsafe food doesn't travel.
26. As a Donor, I want to be notified of the checklist result and the Decision, so that I know what happened.
27. As a Volunteer on another Job of the same Listing, I want a "check carefully" alert when someone rejected at pickup, so that I look closely.
28. As the first Volunteer at a Listing with an Indivisible Dish and 2+ Shares, I want clear instructions (my part = x %), so that I divide it fairly.
29. As that first Volunteer, I want to upload a Split Proof photo before finishing pickup, so that fair division is recorded.
30. As a later Volunteer, I want to see the Split Proof and confirm my part in the checklist, so that I know I got the right amount.
31. As an Org Admin, I want to be told if the Split Proof camera failed, with the Reason, so that I can follow up.

### Delivery
32. As a Volunteer, I want to record Hand-over with a photo, so that I've proof I gave the food.
33. As a Site In-charge, I want to confirm Delivery in one tap (with "I accept" + Reason if Expired), so that it counts quickly and honestly.
34. As a Site In-charge, I want to reject on arrival with a Reason, so that bad food is recorded as Discarded.
35. As a Site In-charge, I want a reminder if I haven't confirmed a Hand-over after 10 minutes, so that Volunteers aren't left waiting.
36. As a Site In-charge, I want to record Served or Discarded later, with reminders, so that I answer when I actually know.
37. As a Volunteer, I want to discard food in transit with a Reason if something goes wrong, so that it's recorded.
38. As everyone on the Listing, I want each pickup, Split Proof, Hand-over, Delivery and Outcome notified, so that nobody is in the dark (D61).
39. As the team, I want only confirmed Deliveries counted in Impact, so that numbers are honest (D46).

## Implementation Decisions

### Modules
- **Job lifecycle domain module** (pure): transitions Assigned → Picked Up / Rejected at Pickup / Cancelled; Picked Up → Handed Over / Discarded; Handed Over → Delivered / Discarded. Invalid → `INVALID_TRANSITION`. Terminal states never reopen (D75). `share_progress(share, jobs)` → claimed / picked up / delivered Plates and whether the Share is Completed.
- **Claim domain function** (pure): `claim(share, plates, volunteer, rules)` → validated amount (min 10 unless fewer left, ≤ unclaimed) or error. Handler applies it with a conditional write on `platesUnclaimed` + creates the Job in one transaction.
- **Pickup domain function** (pure): `evaluate_checklist(answers, rules)` → Reasons (one per "No"); calls `reassess` (`food-safety`) for Holding State; `split_duty(listing, shares, jobs)` → whether this Job must upload Split Proof and each Share's ratio for the Indivisible Dish.
- **Volunteer alert loop** (Step Functions, per accepted Share): alert Available Volunteers of the Org → wait min(5 min, 15 % of time left) → re-alert while `platesUnclaimed > 0` → stop when fully claimed or the Share ends.
- **Location pipeline**: `POST /jobs/{id}/positions` → check caller is the Job's Volunteer and Job is Assigned / Picked Up / Handed Over and trip started → Amazon Location Tracker (`JOB#<jobId>`) → push `job.position` to allowed watchers only (D27) → throttled Expected Arrival recompute (D87).
- **Simulator** (Lambda, demo stage only): signs in as seeded Volunteers, follows an Amazon Location route, posts positions to the same endpoint. Labelled in the UI ("Simulated") and in the video.
- **Reminders** (EventBridge Scheduler one-time): Hand-over +10 min; Site Outcome at Safe-until and 09:00 IST next day. Each checks state before sending.

### API (`docs/api.md` §7–9, with D88 changes)
- `GET /orgs/{orgId}/open-shares`, `POST /shares/{id}/claim { plates }`, `POST /jobs/{id}/release { reason }`.
- `POST /jobs/{id}/start-trip` → tracking on (added to `docs/api.md`).
- `POST /jobs/{id}/pickup { checklist, platesActual, holdingState }` + Decision body. `422 SPLIT_PROOF_REQUIRED` if this Job has split duty and no proof (or no `cannotPhotograph` Reason).
- `POST /jobs/{id}/split-proof { photoKey | cannotPhotograph: reason }`.
- `POST /jobs/{id}/handover { photoKey }`, `POST /jobs/{id}/confirm-delivery` (Decision body; reject → Discarded), `POST /jobs/{id}/site-outcome`, `POST /jobs/{id}/discard`.
- `POST /jobs/{id}/positions`, `GET /jobs/{id}/position` (role-filtered).
- WebSocket: `share.needsVolunteers`, `share.claimed`, `job.stateChanged`, `job.position`, `job.arrivalCaution`, `job.splitProof`, `job.checkCarefully`.

### Events (D84)
`JobAssigned` (Claim), `JobReleased`, `TripStarted`, `JobPickedUp`, `JobRejectedAtPickup`, `SplitProofUploaded`, `JobHandedOver`, `JobDelivered`, `JobDiscarded`, `SiteOutcomeRecorded`, `DecisionMade`. Impact consumes `JobDelivered` and `SiteOutcomeRecorded`.

### Data (in `docs/data-model.md`)
- Job adds `tripStartedAt`, `checklistReasons`, `splitDuty`, `cannotPhotographReason`, `expectedArrival`.
- Share keeps `platesUnclaimed` (D88).
- Positions live in Amazon Location (history for the Job's duration; retention to verify); not copied to DynamoDB except the latest for the Job view.

### Interactions
- Navigation hands off to the device maps app with coordinates (no in-app turn-by-turn).
- Screen Wake Lock while a trip is active; if the browser loses GPS or the tab is hidden, the Volunteer sees "Tracking paused" and watchers see "last seen {time}".
- Photos compressed on device; uploaded via presigned URL (`POST /uploads`, kinds SPLIT_PROOF, HANDOVER).

## UI screens and states

Visual design follows the design document when it arrives; this is the content and state outline.

### Volunteer: home and open Shares
| State | Shows |
|---|---|
| Unavailable | Availability toggle off; "Turn on to get Jobs" |
| Available, none open | "No Jobs near you now" |
| Open Shares | Cards: pickup area → Site area, unclaimed Plates, distance, Spoilage Clock |
| Training needed | Training screen before the first Claim |
| Claiming | Plates stepper (prefilled, min 10 / max unclaimed) |
| Claimed | Job screen |
| Taken | "Someone took these Plates" + refreshed list |

### Volunteer: Job screen
| State | Shows |
|---|---|
| Assigned | Pickup + Site address (exact), Plates, Spoilage Clock, "Navigate", "Start trip", "Drop out" |
| On the way to pickup | Map with own position, "Tracking on", Expected Arrival |
| At pickup | Checklist (5 Yes/No, Holding State, Plates), split instructions if split duty |
| Split duty | "Divide kheer: your part 75 %, leave 25 % covered and labelled" + camera; "Can't take photo" |
| Checklist "No" | Caution with Reasons; Decision sheet |
| Rejected at pickup | Summary; Job ends |
| On the way to Site | Map, Expected Arrival, Spoilage Clock |
| Arrived | "Hand over" + camera |
| Handed over | "Waiting for Site to confirm" |
| Delivered | Thank-you + Meals Served by this Job |
| Tracking paused | Warning banner |
| Error | Retry; nothing lost |

### Donor / Site In-charge: tracking view
| State | Shows |
|---|---|
| Waiting for Volunteers | Claimed x of y Plates |
| Volunteer coming | Map with Volunteer (only on their leg), Expected Arrival, "Simulated" tag if simulator |
| Last seen | Stale position notice |
| Arrival Caution | Amber notice "may arrive after serve buffer" |

### Site In-charge: delivery
| State | Shows |
|---|---|
| Handed over | Photo, Plates, Verdict, Spoilage Clock; "I accept" / "I reject" |
| Expired | Decision needs "I accept" + Reason |
| Delivered | "Record outcome later" + Served / Discarded buttons |
| Outcome pending | Reminder card |
| Outcome recorded | Summary |

### Org Admin: active Jobs map
| State | Shows |
|---|---|
| None active | Empty map of own Sites |
| Active | Volunteers on Jobs, Sites, states; tap for Job detail |

## Acceptance Criteria

1. **Given** an accepted Share with 150 unclaimed Plates, **then** Available Volunteers of the Site's Org get `share.needsVolunteers`; Unavailable ones don't.
2. **Given** a Claim of 40 Plates, **then** a Job of 40 is created as Assigned and unclaimed becomes 110.
3. **Given** 8 Plates unclaimed, **then** a Claim must be exactly 8; given 50 unclaimed, a Claim of 5 → `400 VALIDATION`.
4. **Given** two Claims racing for the last 30 Plates, **then** one succeeds and the other gets `409 PLATES_ALREADY_CLAIMED`.
5. **Given** a Volunteer without training, **then** Claim → `403` and the training screen shows (Stubbed).
6. **Given** a Volunteer drops out, **then** the Job is Cancelled, Plates return to unclaimed and re-alerts resume.
7. **Given** a Sensitive Site, **then** `GET` of open Shares never includes its exact address; `GET /jobs/{id}` includes it after Claim.
8. **Given** positions posted before Start trip or after Hand-over, **then** they are rejected.
9. **Given** a Job on the pickup leg, **then** the Donor can read its position and the Site In-charge cannot; on the delivery leg it is the reverse.
10. **Given** a checklist with "smells OK = No", **then** Caution with that Reason shows and the Volunteer can still accept or reject.
11. **Given** Holding State Room temperature with a high-risk Dish, **then** Reassessment runs and Safe-until can only move earlier.
12. **Given** a Listing with an Indivisible Dish and 2 Shares, **then** the first Volunteer to submit pickup must send Split Proof (or a cannot-photograph Reason, which notifies the Org Admin); later Volunteers see the proof.
13. **Given** a rejection at pickup, **then** the Donor and Volunteers on other Jobs of the Listing are alerted; those Plates are not replanned.
14. **Given** Hand-over, **then** tracking stops; given no Delivery confirmation after 10 min, the Site In-charge gets one reminder.
15. **Given** Delivery confirmed, **then** the Job is Delivered and Meals Served increases by its actual Plates; Hand-over alone never counts.
16. **Given** no Site Outcome, **then** reminders go at Safe-until and 09:00 IST next day; the funnel shows "not recorded".
17. **Given** the simulator, **then** its positions go through the same endpoint and checks as a real phone, and the UI shows "Simulated".
18. Every transition writes an Audit entry and notifies everyone on the Listing (D61).

## Testing Decisions

- Test behaviour at the seams, not internals.
- **Seam 1 — domain (TDD, pytest):** Job transitions, `share_progress`, `claim` limits, `evaluate_checklist`, `split_duty` (one Share, two Shares, first vs later Job, ratios).
- **Seam 2 — API integration (pytest, moto, fake Tracker and Scheduler):** Claim race, drop-out, pickup with and without split proof, role-filtered position reads (D27 matrix), tracking window, delivery Decision, reminders scheduled and skipped when already done, events emitted.
- **Simulator:** one integration test posting a short fixed route.
- **Frontend:** component tests for each Volunteer, tracking and delivery state; fake geolocation and Wake Lock.
- Prior art: `food-safety` and `matching-offers` table-driven domain tests.

## Out of Scope

- Offers and replanning (`matching-offers`); safety rules (`food-safety`).
- Notification channels and templates (`notifications`); Impact views (`impact-dashboard`).
- Volunteer onboarding and profile editing beyond Availability and capacity (`accounts-roles`).
- Background tracking with the app closed (PWA limit), in-app turn-by-turn, multi-drop (D74), Org Admin and cross-org steps (D34, D36), late-volunteer reassign (D37), re-route on Site rejection — Designed.

## Further Notes

- **To verify:** Amazon Location Tracker position history retention; Wake Lock support on target Android browsers; scooter routing in Delhi.
- **Risk:** PWAs lose GPS when the screen locks or the tab is hidden; Wake Lock and the "Tracking paused" state cover the demo, native apps would fix it later.
- **Suggested ticket slices:** Job lifecycle + `share_progress` · `claim` + Claim/release API · Volunteer alert loop · open Shares + Claim UI + training gate · start trip + positions API + Tracker · role-based map views · simulator · Pickup Checklist + Reassessment + pickup API · split duty + Split Proof · pickup UI · Hand-over + Delivery Decision + Site Outcome API · reminders · delivery UI · Org Admin active map.
