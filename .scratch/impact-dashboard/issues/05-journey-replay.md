# 05: Journey of a meal replay

Status: ready-for-agent
Labels: tier:built, impact-dashboard
Spec: `docs/specs/impact-dashboard.md`
Decisions: D53, D93
Blocked by: 04; matching-offers 03

**What to build:** The dashboard replays a recent confirmed Delivery on the map: an animated line between the pickup area and the Site area, with the timeline and the Donor's food photo below. A Platform Admin can hide a journey.

- [ ] `GET /public/impact/views/meal-journey` uses `journey`; route drawn between area centres (criterion 5)
- [ ] `POST /admin/journeys/{listingId}/hide`; hidden → the next journey shows (criterion 6)
- [ ] Replay animation off with `prefers-reduced-motion` (criterion 11)
- [ ] Integration and component tests

## Comments
