# 05: Reject, timeout, reminder and replan

Status: done
Labels: tier:built, matching-offers
Spec: `docs/specs/matching-offers.md`
Decisions: D22, D23, D34, D74, D75, D87
Blocked by: 04

**What to build:** If a Site rejects, doesn't reply in time, or accepts only part, the rest of the food is planned again to other Sites, never back to a Site that said no.

- [x] REMIND schedule fires once at half the Reply Window (`OfferReminder` emitted; `offer.reminder` push deferred to Notifier); at the end the Share is Timed Out (criterion 9)
- [x] `POST /shares/{id}/reject` with Reason; Site added to `excludedSiteIds` (criterion 12)
- [x] Partial accept replans the rest, or makes a Top-up Offer to an accepting Site if under 20 (criterion 11)
- [x] Replan handler: reloads the Listing, plans unplaced Plates, schedules new Offer timers
- [x] `POST /shares/{id}/cancel` for an accepted Share (before any Claim) replans its Plates
- [x] Integration tests for each path

## Comments
- Timers are EventBridge Scheduler schedules, not a workflow (ADR 0004). `OfferReminder` event is emitted; the `offer.reminder` push is the Notifier's job (notifications spec).
- Replan runs inline after the commit (reject, timeout, cancel, accept), retries on Listing conflicts and is safe to call again: it plans only Plates not held by an Offered/accepted Share. A crash between commit and replan leaves Plates unplaced until the next decision on the Listing (risk noted).
- Top-up waits until no Offer is pending, goes to another Site that accepted; none → Donor decides (ticket 06).
- Cancel (Site In-charge) also excludes that Site from this Listing. Cancel button in the UI: not built (API only); comes with the Site's accepted-Share view (jobs-tracking).
