# 08: Hand-over and Delivery

Status: done
Labels: tier:built, jobs-tracking
Spec: `docs/specs/jobs-tracking.md`
Decisions: D6, D46, D75, D89
Blocked by: 06; 04

**What to build:** At the Site the Volunteer marks Hand-over with a photo, tracking stops, and the Site In-charge confirms (or rejects) Delivery. Only a confirmed Delivery counts as Meals Served.

- [x] `POST /jobs/{id}/handover { photoKey }`: Job Handed Over, tracking stops (criterion 14)
- [x] `POST /jobs/{id}/confirm-delivery` with Decision: accept → Delivered (counts actual Plates); reject → Discarded (criterion 15)
- [x] One reminder to the Site In-charge if not confirmed after 10 min
- [x] Delivery screen for the Site In-charge; Hand-over screen for the Volunteer
- [x] Every transition writes an Audit entry and publishes its event so everyone on the Listing is notified (criterion 18)
- [x] Integration and component tests

## Comments
- Done. Hand-over also accepts "Can't take photo" + Reason (like Split Proof), so a broken camera never strands the Volunteer at the Site (D104).
- `POST /jobs/{id}/discard`: Volunteer while Picked Up only; the Site rejects on arrival through `confirm-delivery` (Decision recorded).
- Delivery records `mealServiceId`/`mealServiceDate` (D92) and `platesDelivered` (actual Plates); `JobDelivered.data.plates` is what Impact counts.
- Notifications: events only (`JobHandedOver`, `HandoverNotConfirmed`, `JobDelivered`, `JobDiscarded`, `DecisionMade`); Notifier delivery is the notifications feature.
