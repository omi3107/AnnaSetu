# 02: Stats aggregator and public tiles

Status: ready-for-agent
Labels: tier:built, impact-dashboard
Spec: `docs/specs/impact-dashboard.md`
Decisions: D46, D50, D52, D73
Blocked by: 01; foundation 03; jobs-tracking 08

**What to build:** Anyone can open the public dashboard and see Meals Served, estimated kg and other headline tiles for Delhi, updated within a minute of each confirmed Delivery, in Hindi or English.

- [ ] Aggregator Lambda on core table Streams writes the Stats table; idempotent per stream record (criterion 8)
- [ ] `GET /public/impact?city=&period=` cached ~60 s; area-level only (criterion 7)
- [ ] Dashboard page: tiles, period chips, language switch, "what this means" lines in both languages (criterion 12)
- [ ] Integration tests (duplicate records, cache); component tests

## Comments
