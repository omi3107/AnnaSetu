# 01: Impact rules

Status: ready-for-agent
Labels: tier:built, impact-dashboard
Spec: `docs/specs/impact-dashboard.md`
Decisions: D46, D48, D53, D73, D92, D93
Blocked by: foundation 01

**What to build:** The pure rules behind every impact number: how each event changes the Stats, estimated kg, the hunger gap per area and Meal Service, and a public-safe journey of a meal.

- [ ] `apply(stats, event)` for ListingConfirmed, JobDelivered, SiteOutcomeRecorded and discards, per scope (city, area, Site, Meal Service, Donor, Org) and period; Hand-over alone never counts (criterion 1)
- [ ] `estimated_kg`: share of the Donor's stated kg/litres by Plates, else Plates × 400 g (criterion 2)
- [ ] No Site Outcome counts as "not recorded", never served (criterion 3)
- [ ] `hunger_gap` → % fed per area per Meal Service
- [ ] `journey` returns times, food photo key, Donor Type and areas only; never Hand-over or Split Proof photos, names or addresses (criterion 5)
- [ ] Periods in config (Today IST, last 7 days, winter 1 Nov – 28 Feb); all written test-first

## Comments
