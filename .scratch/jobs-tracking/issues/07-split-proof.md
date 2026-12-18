# 07: Split duty and Split Proof

Status: ready-for-agent
Labels: tier:built, jobs-tracking
Spec: `docs/specs/jobs-tracking.md`
Decisions: D74, D79, D89
Blocked by: 06

**What to build:** When a Listing has an Indivisible Dish and several Shares, the first Volunteer at pickup divides it by Plate ratio and uploads a photo as proof; later Volunteers see the proof and their part.

- [ ] `split_duty` decides which Job must upload proof and each Share's ratio (pure, test-first)
- [ ] Pickup without proof → `422 SPLIT_PROOF_REQUIRED`; `POST /jobs/{id}/split-proof { photoKey | cannotPhotograph: reason }` (criterion 12)
- [ ] Cannot-photograph Reason notifies the Org Admin
- [ ] Later Volunteers' pickup screens show the proof and their ratio (`job.splitProof`)
- [ ] Integration and component tests; this is a required demo beat (D79)

## Comments
