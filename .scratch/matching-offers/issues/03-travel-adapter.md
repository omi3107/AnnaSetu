# 03: Travel time adapter

Status: done
Labels: tier:built, matching-offers
Spec: `docs/specs/matching-offers.md`
Decisions: D21, D64, D87
Blocked by: foundation 01, 03

**What to build:** Route times from pickup to candidate Sites by car and scooter, from Amazon Location, in one matrix call per planning round and cached per Listing for 10 min.

- [x] Route calculator added to `GeoStack` in `ap-south-1`
- [x] Adapter returns minutes per Site and vehicle; cache hit within 10 min makes no new call
- [x] Falls back to straight-line estimate with a Reason if the service fails
- [x] Integration tests with a fake Location client

**Notes:** Unverified: scooter routing quality in Delhi; note findings in the spec.

## Comments
- Uses Amazon Location **Routes v2** (`geo-routes:CalculateRouteMatrix`, Car / Scooter): it needs no route calculator resource, only an IAM permission on `provider/default`, granted to the matching Lambdas in `ApiStack` (there is no separate GeoStack; the Place Index lives in `ApiStack` too). Assumed available in `ap-south-1`: verify on first deploy.
- Cache is in the Lambda container (per Listing + vehicle, 10 min); a failed round is not cached. Fallback: straight line × 1.4 at 20 km/h (`travelFallback` in `match_rules_v1`).
- Scooter routing quality in Delhi: not verified (needs real AWS).
