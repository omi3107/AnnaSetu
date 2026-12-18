# 03: Confirm Listing with Decision

Status: ready-for-agent
Labels: tier:built, food-safety
Spec: `docs/specs/food-safety.md`
Decisions: D6, D10, D61, D84, D85
Blocked by: 02

**What to build:** A Donor confirms a Listing. The shared Decision recorder and Decision sheet ("I accept" / "I reject" + Reason) are built here and reused by Offers, pickup and delivery. Unsafe or Expired food needs an explicit accept with a Reason.

- [ ] Confirm stores the Verdict snapshot with Rules Version and writes `VERDICT_SET` + the Decision to the Audit Log (criterion 12)
- [ ] Unsafe/Expired confirm without accept + Reason returns `422 ACCEPT_REQUIRED`; nothing changes (criterion 11)
- [ ] Confirm runs `validate_for_confirm` (speak-to-list 01) and returns `422 VALIDATION` with the problems (speak-to-list criteria 9–10)
- [ ] Reject without a Reason returns `400 VALIDATION` (criterion 17)
- [ ] `DecisionMade` and `ListingConfirmed` events are published
- [ ] Decision sheet covers all UI states in the spec (submitting, 409 conflict, error, offline "Connect to decide")
- [ ] Decision recorder unit tests; API integration tests; component tests

## Comments
