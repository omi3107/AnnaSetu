# 04: Offer a Share and accept it

Status: done
Labels: tier:built, matching-offers
Spec: `docs/specs/matching-offers.md`
Decisions: D6, D21, D22, D61, D84, D87, D88
Blocked by: 02, 03; food-safety 03; foundation 04, 05; accounts-roles 02

**What to build:** When a Listing is confirmed, its Shares are planned and each is offered to one Site. The Site In-charge sees the Offer in their inbox with Verdict, Spoilage Clock and Match Reason, and accepts it (all or some Plates). The accepted Plates then wait for Volunteers to Claim them.

- [x] `ListingConfirmed` → plan → Offer sent with Reply Window timers on EventBridge Scheduler (ADR 0004) (`ShareOffered` emitted; `offer.new` push deferred to Notifier)
- [x] `GET /sites/{siteId}/offers?state=OFFERED`; Offer inbox UI with all spec states (uses the food-safety Decision sheet)
- [x] `POST /shares/{id}/accept` with Decision + optional `plates`: conditional write on state + version; second accept → `409 SHARE_NOT_OFFERED` (criterion 10)
- [x] Accept: no Job yet, Share's Plates become unclaimed, `ShareAccepted` emitted for Volunteer alerts (criterion 15)
- [x] Every Offer and Decision in the Audit Log with score factors and config version (criterion 17)
- [x] Integration tests (fake Offer timers); component tests for the inbox

## Comments
- Offer timers use EventBridge Scheduler instead of a Step Functions workflow per Share (ADR 0004).
- `offer.new` WebSocket push is left to the Notifier (notifications spec): `ShareOffered` is emitted; the inbox polls every 5 s (D64 fallback).
- Inbox and accept are allowed for the Site In-charge (accept) and its Org Admin (view only, D78 Designed).
