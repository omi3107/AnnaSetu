# 2026-12-20: UI redesign (D112), mobile first

## Done
- Tokens, role-aware bottom nav, "List food" button.
- Splash, Landing (`/` signed out), Sign-in with snow (`frontend/src/design/winter/`).
- Donor home feed (from `GET /impact/me`), Speak, draft review, matching progress.
- Site, Volunteer, alerts, account, onboarding, impact, Organization and admin restyle.
- Commits on `main`, pushed; deployed to Amplify (manual job 4).

## Verified
- 296 frontend tests, typecheck and build pass.
- Live: landing, impact, sign-in load at phone size; service worker active in Edge. Signed-in screens not checked live.
- Screenshots at 390×844 with fake API data. Not checked: real AWS, real phone, desktop, Hindi on most screens, contrast.

## Not built from `docs/design/`
- FSSAI Label has a component but no route (demo beat 7).
- `GET /listings` is not in the backend, so Donor home shows no drafts or Dish names.
- Map bottom sheet, Material Symbols, desktop Untitled UI layouts.
- Speak screen keeps the bottom nav.

## Next
1. Check on a real phone: sign-in code, mic, photo, GPS, push alerts.
2. Redeploy = build with live `VITE_*` values (see stack outputs; map key and VAPID public key are in the live bundle), zip `frontend/dist` contents, Amplify `CreateDeployment` → upload → `StartDeployment`. No repo link.

## Live end-to-end test (browser)
- Donor → Caution → Site accept → Volunteer claim/pickup/hand-over → Site confirm → impact 60 meals: works.
- Fixed: job photo uploads (Split Proof, Hand-over) crashed on live (Uploads Lambda had no audit/event settings); now uses only job store + media. Api stack redeployed; live Lambda checked.
- Not re-run with a real hand-over photo (needs 3 sign-ins). Mic, camera, GPS, push: phone only.

## Sage restyle + listing fixes (D113)
- Palette swapped to warm sage/oatmeal (tokens only); BoardUI not adopted (needs Tailwind v4).
- Listing: "Keep this dish together" switch, Confirm at end of form, speech language choice (default Hindi).
- Pushed `9a6f7a9`; Amplify manual job 6 SUCCEED, live bundle `index-CTMN6JNt.js`.
- Open: real Hindi speech untested on phone; PNG app icons still old blue.
