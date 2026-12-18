# Handoff 2026-12-18: accounts-roles 01–02, speak-to-list 01–02, food-safety routes

## Status
- Done on `main` (not pushed): accounts-roles 01–02, speak-to-list 01–02, food-safety 02/03/06 route parts. Food-safety 04 (cancel alerts on withdraw/close) still open.
- Tests: backend 531, infra 40, frontend 123 pass; ruff clean; `cdk synth` and `npm run build` pass.
- Decisions: D95 (accounts/roles build details), D96 (draft Listing build details).

## What exists now
- Sign-in: Cognito Essentials email code (`AuthStack`), `GET/PATCH /me`, `X-Active-Role` checked server-side via `services.accounts.acting_role` + `authorize`.
- Listings: `POST /listings`, `GET/PATCH /listings/{id}`, `POST /listings/{id}/confirm`, `GET /listings/{id}/label`, `POST /uploads` (PHOTO). One `Listings` Lambda routes by resource.
- Frontend: `/sign-in`, `/welcome`, `/account`, `/list` ("Fill in myself") → `/list/:listingId` review form.

## Needs the user's OK
- Deploy (Cognito Essentials cost, 50 emails/day limit, real email-code check, S3 presigned PUT + CORS from a browser).
- Push to GitHub.
- Before production: user-enumeration trade-off at sign-up (D95), CORS `*` on API and media bucket.

## Next
1. accounts-roles 03 → 07 (03 adds Amazon Location place search to a `GeoStack`).
2. speak-to-list 03 → 06 (07 is the manual Hinglish check).
3. food-safety 04: cancel clock alerts on withdraw/close (with the Listing lifecycle ticket).

## Known gaps
- Repeat `Idempotency-Key` on confirm gives `409 INVALID_TRANSITION`, not the first result (no shared POST idempotency yet).
- Pickup address shown read-only on the review form (map picker with accounts-roles 03).
- `frontend/tsconfig.tsbuildinfo` is an untracked build artifact from a local `tsc -b`; safe to ignore or delete.
