# 02: Frontend skeleton

Status: ready-for-agent
Labels: tier:built, foundation
Spec: `docs/architecture.md` (no spec; foundation)
Decisions: D65, D67
Blocked by: None (can start immediately)

**What to build:** A PWA shell a user can open on a phone or desktop: routing, Hindi/English switch, shared design tokens, and an API client that sends the sign-in token and active-role header.

- [ ] React + TypeScript + Vite app builds and runs locally; installable as a PWA (manifest + service worker)
- [ ] react-i18next set up with `hi` and `en`; a language switch changes all visible text; missing keys fail a test
- [ ] Design tokens live in one place and are used by both the mobile (Material 3) and desktop (Untitled UI) shells
- [ ] Feature folders under `features/<feature>/` match spec names
- [ ] API client adds auth token, active-role header and idempotency key; maps the error format in `docs/api.md` to typed errors
- [ ] Component test setup runs in CI-style `npm test`

**Notes:** UI details wait for the user's design document; keep styling minimal and token-driven.

## Comments
