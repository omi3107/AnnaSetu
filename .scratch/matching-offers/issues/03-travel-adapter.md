# 03: Travel time adapter

Status: ready-for-agent
Labels: tier:built, matching-offers
Spec: `docs/specs/matching-offers.md`
Decisions: D21, D64, D87
Blocked by: foundation 01, 03

**What to build:** Route times from pickup to candidate Sites by car and scooter, from Amazon Location, in one matrix call per planning round and cached per Listing for 10 min.

- [ ] Route calculator added to `GeoStack` in `ap-south-1`
- [ ] Adapter returns minutes per Site and vehicle; cache hit within 10 min makes no new call
- [ ] Falls back to straight-line estimate with a Reason if the service fails
- [ ] Integration tests with a fake Location client

**Notes:** Unverified: scooter routing quality in Delhi; note findings in the spec.

## Comments
