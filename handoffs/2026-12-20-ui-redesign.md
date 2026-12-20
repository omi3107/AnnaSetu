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
