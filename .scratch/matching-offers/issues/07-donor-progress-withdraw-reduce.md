# 07: Donor progress, withdraw and reduce Plates

Status: ready-for-agent
Labels: tier:built, matching-offers
Spec: `docs/specs/matching-offers.md`
Decisions: D75, D87
Blocked by: 04

**What to build:** The Donor watches each Share's progress on one screen (offered, accepted, claimed, delivered) and can withdraw the Listing or lower its Plates while Offers are open.

- [ ] Donor progress screen shows Shares with state, Site area (exact address only per D27), Plates, Caution, live via WebSocket
- [ ] `POST /listings/{id}/withdraw`: Offered Shares → Withdrawn, Sites see "Donor withdrew", no Job created (criterion 14)
- [ ] `PATCH /listings/{id} { plates }` lower only; shrinks or withdraws open Offers
- [ ] Integration and component tests

## Comments
