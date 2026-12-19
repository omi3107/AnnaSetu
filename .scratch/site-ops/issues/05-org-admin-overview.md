# 05: Org Admin overview

Status: done
Labels: tier:built, site-ops
Spec: `docs/specs/site-ops.md`
Decisions: D27, D78, D92, D107
Blocked by: 02; jobs-tracking 10

**What to build:** An Org Admin sees their Organization on one screen: each Site's Headcount, Need, pause state and pending Offers, their Volunteers, active Jobs on a map, alerts and Impact, and can set Headcount or pause for any own Site.

- [x] `GET /orgs/{orgId}/overview` (one query, cached 15 s); only own Sites, Volunteers and Jobs (criterion 12)
- [x] Overview screen with all spec states; embeds the active Jobs map (jobs-tracking 10)
- [x] Headcount and pause actions reuse ticket 02's endpoints
- [x] Integration and component tests

## Comments
- Impact summary (spec story 21) not on this screen yet: it needs impact-dashboard's Meals Served rules (D93). No box for it here; add it with impact-dashboard 01.
