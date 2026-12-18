# 02: Headcount, pause and Site settings

Status: ready-for-agent
Labels: tier:built, site-ops
Spec: `docs/specs/site-ops.md`
Decisions: D27, D76, D92
Blocked by: 01; foundation 04; accounts-roles 02

**What to build:** The Site In-charge enters Headcount per Meal Service, pauses Offers when full or closed, and sets storage; the Org Admin can also change Meal Services, Diets, reheating, Sensitive flag and address.

- [ ] `GET /sites/{siteId}` with Meal Services, today's Headcount and Need per service, pause state
- [ ] `PUT /sites/{siteId}/headcount/{date}/{mealServiceId}`; Org Admin on behalf → Audit says "on behalf of Site" (criterion 9)
- [ ] `POST /sites/{siteId}/pause`; paused Sites never get Offers until resume (criterion 6)
- [ ] `PATCH /sites/{siteId}` field rules per role; Site In-charge changing the Sensitive flag → `403` (criterion 8); overlaps → `400 VALIDATION` (criterion 10)
- [ ] Events `HeadcountSet`, `SiteSettingsChanged`, `SitePaused`, `SiteResumed`
- [ ] Site home and Site settings screens with all spec states, incl. "Same as yesterday"
- [ ] Integration and component tests

## Comments
