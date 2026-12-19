# 05: Journey of a meal replay

Status: done
Labels: tier:built, impact-dashboard
Spec: `docs/specs/impact-dashboard.md`
Decisions: D53, D93
Blocked by: 04; matching-offers 03

**What to build:** The dashboard replays a recent confirmed Delivery on the map: an animated line between the pickup area and the Site area, with the timeline and the Donor's food photo below. A Platform Admin can hide a journey.

- [x] `GET /public/impact/views/meal-journey` uses `journey`; route drawn between area centres (criterion 5)
- [x] `POST /admin/journeys/{listingId}/hide`; hidden → the next journey shows (criterion 6)
- [x] Replay animation off with `prefers-reduced-motion` (criterion 11)
- [x] Integration and component tests

## Comments
- Journey index (`JOURNEYS#delhi` items in Stats) written in the aggregator's transaction; newest unhidden journey within 7 days. Route is a straight line between area centres (no Amazon Location route call: cost, and centres are not real roads) (D108). Public cache means a hide shows within ~60 s.
