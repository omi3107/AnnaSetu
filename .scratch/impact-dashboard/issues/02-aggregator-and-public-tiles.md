# 02: Stats aggregator and public tiles

Status: done
Labels: tier:built, impact-dashboard
Spec: `docs/specs/impact-dashboard.md`
Decisions: D46, D50, D52, D73
Blocked by: 01; foundation 03; jobs-tracking 08

**What to build:** Anyone can open the public dashboard and see Meals Served, estimated kg and other headline tiles for Delhi, updated within a minute of each confirmed Delivery, in Hindi or English.

- [x] Aggregator Lambda on core table Streams writes the Stats table; idempotent per stream record (criterion 8)
- [x] `GET /public/impact?city=&period=` cached ~60 s; area-level only (criterion 7)
- [x] Dashboard page: tiles, period chips, language switch, "what this means" lines in both languages (criterion 12)
- [x] Integration tests (duplicate records, cache); component tests

## Comments
- Aggregator subscribes to domain events on the bus (ADR 0001 pattern), not raw Streams; exactly once via an `EVT#<eventId>` marker in the same Stats transaction (D108).
- Cache: `Cache-Control: public, max-age=60` + 60 s per-container cache; no paid API Gateway cache (D108).
