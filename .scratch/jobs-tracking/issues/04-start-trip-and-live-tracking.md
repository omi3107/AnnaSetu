# 04: Start trip and Live Tracking

Status: done
Labels: tier:built, jobs-tracking
Spec: `docs/specs/jobs-tracking.md`
Decisions: D27, D87, D89
Blocked by: 02; foundation 05; matching-offers 03

**What to build:** The Volunteer taps Start trip and their position is shared every ~10 s until Hand-over. The Donor sees them on the way to pickup, the Site In-charge on the way to the Site, each on a live map with Expected Arrival.

- [x] `POST /jobs/{id}/start-trip`; `POST /jobs/{id}/positions` only from the Job's Volunteer, after Start trip and before Hand-over (criterion 8)
- [x] Positions go to the Amazon Location Tracker (`JOB#<jobId>`; tracker added to `GeoStack`); latest kept on the Job
- [x] `job.position` and `GET /jobs/{id}/position` only to allowed watchers: Donor on pickup leg, Site In-charge on delivery leg, Volunteer's Org Admin, Platform Admin (criterion 9, D27, D93)
- [x] Expected Arrival recomputed at most every 2 min; crossing Safe-until − 30 min sends one `job.arrivalCaution`
- [x] Volunteer screen keeps the screen awake; "Tracking paused" / "last seen {time}" states; navigation opens the device maps app
- [x] MapLibre map component for Donor and Site views; integration and component tests

**Notes:** Unverified: Wake Lock and GPS behaviour on Android when the screen locks; Tracker history retention.

## Comments

- No `GeoStack` exists: the Tracker lives in `ApiStack._jobs` (`annasetu-jobs-<stage>`).
- `job.position` WebSocket push not sent (Notifier pending): watchers poll `GET /listings/{id}/jobs`, `GET /sites/{siteId}/jobs`, `GET /jobs/{id}/position` every 5 s. Positions are not domain events (cost); TripStarted and JobArrivalCaution are.
- Simulator marks positions with `simulated: true`; the view shows "Simulated".
- Still unverified on real devices: Wake Lock / GPS when the screen locks; Tracker history retention.
