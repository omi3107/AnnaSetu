# 02: Typed-form draft (Fill in myself)

Status: done
Labels: tier:built, speak-to-list
Spec: `docs/specs/speak-to-list.md`
Decisions: D26, D28, D86, D82
Blocked by: 01; foundation 02, 03, 04; accounts-roles 02

**What to build:** A Donor can create a draft Listing and fill it in by hand: add photos, Dishes, Plates, Cooked Time, Holding State and pickup details, and see what still blocks confirm. This is the path that always works, even when voice or AI fails.

- [x] `POST /listings` creates a Draft with pickup address prefilled from the Donor profile
- [x] `POST /uploads` returns a presigned PUT for photos; photos are compressed on the device (long edge ~1600 px), 1–5 allowed
- [x] `PATCH /listings/{id}` saves fields (marked `source: DONOR`) and returns the `validate_for_confirm` problems
- [x] Review form shows all fields and states from the spec (ready, gap, invalid, saving, draft expired); Confirm disabled while problems remain (criterion 9)
- [x] Drafts expire after 24 h (DynamoDB TTL); opening one shows "This draft expired" (criterion 15)
- [x] Integration tests for the API; component tests for the form

## Comments

2026-12-18: Done on `main`. `services/listings.py` + REST `listings` / `uploads` Lambdas (26 route tests, moto DynamoDB + S3); `/list` "Fill in myself" → `/list/:listingId` review form with autosave, preview Verdict, problems, Decision sheet, confirmed and expired screens (8 component tests + 2 client tests). Decisions in D96 (draft edits not audited, `404 DRAFT_EXPIRED`, 5 MB photo check, address shown to Donor/Admin only).
- Not built here: "Low confidence" highlighting (needs AI extraction, later tickets); editing the pickup address itself (shown read-only, map picker later); repeat `Idempotency-Key` on confirm returns `409 INVALID_TRANSITION` rather than the first result.
- Not verified: real S3 presigned PUT + CORS from a browser (needs a deploy).
