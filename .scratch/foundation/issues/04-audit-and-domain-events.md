# 04: Audit Log and domain events

Status: ready-for-agent
Labels: tier:built, foundation
Spec: `docs/architecture.md` (no spec; foundation)
Decisions: D61, D80, D84
Blocked by: 01, 03

**What to build:** One way for every feature to save a state change: the change and its Audit Log entry are written together in one transaction, then a domain event is published to the bus. Later features reuse this instead of writing their own.

- [ ] A unit-of-work helper writes the item change + Audit entry (actor, role, action, Rules Version, snapshot) in one DynamoDB transaction; either both are saved or neither
- [ ] After commit, a domain event (`type`, `id`, `occurredAt`, payload) is published; publish failure is retried and lands in the dead-letter queue, never loses the saved change
- [ ] Audit table is append-only (no update/delete permission for any handler)
- [ ] Consumers can ignore duplicates using the event id (helper + test)
- [ ] Integration tests with moto cover success, transaction conflict and publish failure

## Comments
