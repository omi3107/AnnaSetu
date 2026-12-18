# 06: FSSAI Label view and print

Status: done
Labels: tier:built, food-safety
Spec: `docs/specs/food-safety.md`
Decisions: D7, D85
Blocked by: 03

**What to build:** Each Listing has an FSSAI Label anyone on the Listing can open or print: food names, source, preparation date, last date of consumption, Diet, allergens and Listing ref.

- [x] Label shows every field in the spec, including "Not known, assumed {time}" for unknown Cooked Time
- [x] "Updated after pickup" note appears after a Reassessment
- [x] Print layout fits A6 / receipt width
- [x] Renders in Hindi and English (criterion 19); component tests for both

## Comments

2026-12-18: Done on `feat/food-safety`. Label fields `domain/label.py`, stored on confirm and updated on Reassessment; `services.food_safety.get_label` adds the source; `FssaiLabel` component (A6 print CSS, hi/en tests). The `GET /listings/{id}/label` route handler (access check D27, Donor name from the profile) lands with accounts-roles 02.

2026-12-18: `GET /listings/{id}/label` route done on `main`: access via `LISTING_VIEW` for anyone on the Listing (D27), source name = Donor `businessName`; route tests for Donor allowed / outsider `403 NOT_YOURS`.
