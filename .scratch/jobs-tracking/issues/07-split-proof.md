# 07: Split duty and Split Proof

Status: done
Labels: tier:built, jobs-tracking
Spec: `docs/specs/jobs-tracking.md`
Decisions: D74, D79, D89
Blocked by: 06

**What to build:** When a Listing has an Indivisible Dish and several Shares, the first Volunteer at pickup divides it by Plate ratio and uploads a photo as proof; later Volunteers see the proof and their part.

- [x] `split_duty` decides which Job must upload proof and each Share's ratio (pure, test-first)
- [x] Pickup without proof → `422 SPLIT_PROOF_REQUIRED`; `POST /jobs/{id}/split-proof { photoKey | cannotPhotograph: reason }` (criterion 12)
- [x] Cannot-photograph Reason notifies the Org Admin
- [x] Later Volunteers' pickup screens show the proof and their ratio (`job.splitProof`)
- [x] Integration and component tests; this is a required demo beat (D79)

## Comments

- Upload kinds `SPLIT_PROOF` / `HANDOVER` on `POST /uploads {kind, jobId, contentType}` (keys `jobs/<jobId>/<kind>/…`).
- Org Admin notice = `SplitProofSkipped` event with `notifyOrgAdmin: true`; `job.splitProof` = `SplitProofUploaded` with `otherVolunteers`. Pushes wait for the Notifier; screens poll.
- A reject at pickup never needs Split Proof.
