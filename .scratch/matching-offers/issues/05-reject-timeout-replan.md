# 05: Reject, timeout, reminder and replan

Status: ready-for-agent
Labels: tier:built, matching-offers
Spec: `docs/specs/matching-offers.md`
Decisions: D22, D23, D34, D74, D75, D87
Blocked by: 04

**What to build:** If a Site rejects, doesn't reply in time, or accepts only part, the rest of the food is planned again to other Sites, never back to a Site that said no.

- [ ] Workflow sends one reminder at half the Reply Window (`offer.reminder`); at the end the Share is Timed Out (criterion 9)
- [ ] `POST /shares/{id}/reject` with Reason; Site added to `excludedSiteIds` (criterion 12)
- [ ] Partial accept replans the rest, or makes a Top-up Offer to an accepting Site if under 20 (criterion 11)
- [ ] Replan handler: reloads the Listing, plans unplaced Plates, starts new workflows
- [ ] `POST /shares/{id}/cancel` for an accepted Share (before any Claim) replans its Plates
- [ ] Integration tests for each path

## Comments
