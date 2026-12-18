# 04: Start trip and Live Tracking

Status: ready-for-agent
Labels: tier:built, jobs-tracking
Spec: `docs/specs/jobs-tracking.md`
Decisions: D27, D87, D89
Blocked by: 02; foundation 05; matching-offers 03

**What to build:** The Volunteer taps Start trip and their position is shared every ~10 s until Hand-over. The Donor sees them on the way to pickup, the Site In-charge on the way to the Site, each on a live map with Expected Arrival.

- [ ] `POST /jobs/{id}/start-trip`; `POST /jobs/{id}/positions` only from the Job's Volunteer, after Start trip and before Hand-over (criterion 8)
- [ ] Positions go to the Amazon Location Tracker (`JOB#<jobId>`; tracker added to `GeoStack`); latest kept on the Job
- [ ] `job.position` and `GET /jobs/{id}/position` only to allowed watchers: Donor on pickup leg, Site In-charge on delivery leg, Volunteer's Org Admin, Platform Admin (criterion 9, D27, D93)
- [ ] Expected Arrival recomputed at most every 2 min; crossing Safe-until − 30 min sends one `job.arrivalCaution`
- [ ] Volunteer screen keeps the screen awake; "Tracking paused" / "last seen {time}" states; navigation opens the device maps app
- [ ] MapLibre map component for Donor and Site views; integration and component tests

**Notes:** Unverified: Wake Lock and GPS behaviour on Android when the screen locks; Tracker history retention.

## Comments
