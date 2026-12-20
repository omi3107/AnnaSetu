# 2026-12-20: UI redesign (D112), mobile first

## Done
- Tokens, role-aware bottom nav, "List food" button.
- Splash, Landing (`/` signed out), Sign-in with snow (`frontend/src/design/winter/`).
- Donor home feed (from `GET /impact/me`), Speak, draft review, matching progress.
- Site, Volunteer, alerts, account, onboarding, impact, Organization and admin restyle.
- Commits on `main`, pushed; live app not yet redeployed.

## Verified
- 296 frontend tests, typecheck and build pass.
- Screenshots at 390×844 with fake API data. Not checked: real AWS, real phone, desktop, Hindi on most screens, contrast.

## Not built from `docs/design/`
- FSSAI Label has a component but no route (demo beat 7).
- `GET /listings` is not in the backend, so Donor home shows no drafts or Dish names.
- Map bottom sheet, Material Symbols, desktop Untitled UI layouts.
- Speak screen keeps the bottom nav.

## Next
1. Pushed to GitHub. Amplify (`main.d2zhv6chprqcpl.amplifyapp.com`) has no repo link: build and upload by hand, then check on a phone.
