# 02: Frontend skeleton

Status: done
Labels: tier:built, foundation
Spec: `docs/architecture.md` (no spec; foundation)
Decisions: D65, D67
Blocked by: None (can start immediately)

**What to build:** A PWA shell a user can open on a phone or desktop: routing, Hindi/English switch, shared design tokens, and an API client that sends the sign-in token and active-role header.

- [x] React + TypeScript + Vite app builds and runs locally; installable as a PWA (manifest + service worker)
- [x] react-i18next set up with `hi` and `en`; a language switch changes all visible text; missing keys fail a test
- [x] Design tokens live in one place and are used by both the mobile (Material 3) and desktop (Untitled UI) shells
- [x] Feature folders under `features/<feature>/` match spec names
- [x] API client adds auth token, active-role header and idempotency key; maps the error format in `docs/api.md` to typed errors
- [x] Component test setup runs in CI-style `npm test`

**Notes:** UI details wait for the user's design document; keep styling minimal and token-driven.

## Comments

- 2026-12-18 done on `feat/foundation-frontend-skeleton`. `npm test` 44 passed, `npm run build` ok; SW active + manifest icons served in `vite preview`.
  - No UI kit packages yet: both shells follow M3 / Untitled UI layout patterns using token CSS vars only. Pick kit packages after the design document.
  - i18n keys are typed against `en.json` (typo fails `tsc`) plus a test for hi/en parity, empty strings and keys used in code.
  - Nav shows all destinations; becomes role-aware with the accounts-roles Role switcher. `lib/api/session.ts` is the hook point for Cognito token + active role.
  - `npm audit`: 4 moderate in `vite-plugin-pwa` → `workbox-build` → `minimatch` (build-time only). Fix needs a downgrade; left as is.
