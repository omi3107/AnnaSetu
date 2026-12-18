# 08: Hand-over and Delivery

Status: ready-for-agent
Labels: tier:built, jobs-tracking
Spec: `docs/specs/jobs-tracking.md`
Decisions: D6, D46, D75, D89
Blocked by: 06; 04

**What to build:** At the Site the Volunteer marks Hand-over with a photo, tracking stops, and the Site In-charge confirms (or rejects) Delivery. Only a confirmed Delivery counts as Meals Served.

- [ ] `POST /jobs/{id}/handover { photoKey }`: Job Handed Over, tracking stops (criterion 14)
- [ ] `POST /jobs/{id}/confirm-delivery` with Decision: accept → Delivered (counts actual Plates); reject → Discarded (criterion 15)
- [ ] One reminder to the Site In-charge if not confirmed after 10 min
- [ ] Delivery screen for the Site In-charge; Hand-over screen for the Volunteer
- [ ] Every transition writes an Audit entry and publishes its event so everyone on the Listing is notified (criterion 18)
- [ ] Integration and component tests

## Comments
