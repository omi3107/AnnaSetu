# 03: Donor sign-up

Status: done
Labels: tier:built, accounts-roles
Spec: `docs/specs/accounts-roles.md`
Decisions: D13, D14, D15, D45, D70, D91
Blocked by: 02

**What to build:** A caterer, restaurant, function organizer or religious place signs up as a Donor in a few steps and can list food straight away once the licence format check passes.

- [x] `POST /me/roles/donor` with Donor Type, business name, licence (own or Licensed Caterer), address and terms; ACTIVE at once (criterion 3)
- [x] Bad licence format or missing caterer for Function Organizer / Religious Place without own number → `400 VALIDATION` (criteria 4, 5)
- [x] `GET /terms/current`, `POST /me/terms`; a new terms version must be accepted before the next confirm (criterion 11)
- [x] Address via Amazon Location Places search (India) + draggable pin; area name stored for privacy-safe display (adds the place index to `GeoStack`)
- [x] Sign-up UI steps with all spec states; integration and component tests

## Comments
- 2026-12-18: Done; map pin added after the user approved `maplibre-gl`. Address search (Amazon Location, India) and "Use my location" work, with a fake place list locally (D97). The pin needs `maplibre-gl`, a new package: waiting for the user's OK. Place index is in the Api stack (no `GeoStack` exists yet); synth only, not deployed.
