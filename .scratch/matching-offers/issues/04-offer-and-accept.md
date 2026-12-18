# 04: Offer a Share and accept it

Status: ready-for-agent
Labels: tier:built, matching-offers
Spec: `docs/specs/matching-offers.md`
Decisions: D6, D21, D22, D61, D84, D87, D88
Blocked by: 02, 03; food-safety 03; foundation 04, 05; accounts-roles 02

**What to build:** When a Listing is confirmed, its Shares are planned and each is offered to one Site. The Site In-charge sees the Offer in their inbox with Verdict, Spoilage Clock and Match Reason, and accepts it (all or some Plates). The accepted Plates then wait for Volunteers to Claim them.

- [ ] `ListingConfirmed` → plan → one Step Functions workflow per Share sends the Offer (`ShareOffered`, `offer.new`)
- [ ] `GET /sites/{siteId}/offers?state=OFFERED`; Offer inbox UI with all spec states (uses the food-safety Decision sheet)
- [ ] `POST /shares/{id}/accept` with Decision + optional `plates`: conditional write on state + version; second accept → `409 SHARE_NOT_OFFERED` (criterion 10)
- [ ] Accept: no Job yet, Share's Plates become unclaimed, `ShareAccepted` emitted for Volunteer alerts (criterion 15)
- [ ] Every Offer and Decision in the Audit Log with score factors and config version (criterion 17)
- [ ] Integration tests (fake workflow callbacks); component tests for the inbox

## Comments
