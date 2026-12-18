# 02: Typed-form draft (Fill in myself)

Status: ready-for-agent
Labels: tier:built, speak-to-list
Spec: `docs/specs/speak-to-list.md`
Decisions: D26, D28, D86, D82
Blocked by: 01; foundation 02, 03, 04; accounts-roles 02

**What to build:** A Donor can create a draft Listing and fill it in by hand: add photos, Dishes, Plates, Cooked Time, Holding State and pickup details, and see what still blocks confirm. This is the path that always works, even when voice or AI fails.

- [ ] `POST /listings` creates a Draft with pickup address prefilled from the Donor profile
- [ ] `POST /uploads` returns a presigned PUT for photos; photos are compressed on the device (long edge ~1600 px), 1–5 allowed
- [ ] `PATCH /listings/{id}` saves fields (marked `source: DONOR`) and returns the `validate_for_confirm` problems
- [ ] Review form shows all fields and states from the spec (ready, gap, invalid, saving, draft expired); Confirm disabled while problems remain (criterion 9)
- [ ] Drafts expire after 24 h (DynamoDB TTL); opening one shows "This draft expired" (criterion 15)
- [ ] Integration tests for the API; component tests for the form

## Comments
