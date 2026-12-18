# 06: FSSAI Label view and print

Status: ready-for-agent
Labels: tier:built, food-safety
Spec: `docs/specs/food-safety.md`
Decisions: D7, D85
Blocked by: 03

**What to build:** Each Listing has an FSSAI Label anyone on the Listing can open or print: food names, source, preparation date, last date of consumption, Diet, allergens and Listing ref.

- [ ] Label shows every field in the spec, including "Not known, assumed {time}" for unknown Cooked Time
- [ ] "Updated after pickup" note appears after a Reassessment
- [ ] Print layout fits A6 / receipt width
- [ ] Renders in Hindi and English (criterion 19); component tests for both

## Comments
