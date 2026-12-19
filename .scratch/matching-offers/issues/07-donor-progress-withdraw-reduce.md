# 07: Donor progress, withdraw and reduce Plates

Status: done
Labels: tier:built, matching-offers
Spec: `docs/specs/matching-offers.md`
Decisions: D75, D87
Blocked by: 04

**What to build:** The Donor watches each Share's progress on one screen (offered, accepted, claimed, delivered) and can withdraw the Listing or lower its Plates while Offers are open.

- [x] Donor progress screen shows Shares with state, Site area (exact address only per D27), Plates, Caution; updates by 5 s polling (D64 fallback; WebSocket push deferred to notifications spec)
- [x] `POST /listings/{id}/withdraw`: Offered Shares → Withdrawn, Sites see "Donor withdrew", no Job created (criterion 14)
- [x] `PATCH /listings/{id} { plates }` lower only; shrinks or withdraws open Offers
- [x] Integration and component tests

## Comments
- Progress shows on `/list/:listingId` once confirmed (`GET /listings/{id}` now returns `shares` to the Donor and Platform Admin). Live updates poll every 5 s (D64 fallback); WebSocket `share.stateChanged` push is the Notifier's job.
- Withdraw: Offered → Withdrawn, accepted (nothing claimed) → Cancelled, Listing → Withdrawn, Offer timers and Spoilage Clock alerts cancelled. Refused once a Volunteer has claimed Plates (partial withdraw comes with jobs-tracking).
- Lower Plates: unplaced Plates go first, then Offered Shares shrink newest first (0 → Withdrawn). Accepted Plates never shrink (`409`, ask the Site to cancel).
