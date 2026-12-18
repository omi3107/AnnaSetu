# 04: Audit Log and domain events

Status: done
Labels: tier:built, foundation
Spec: `docs/architecture.md` (no spec; foundation)
Decisions: D61, D80, D84
Blocked by: 01, 03

**What to build:** One way for every feature to save a state change: the change and its Audit Log entry are written together in one transaction, then a domain event is published to the bus. Later features reuse this instead of writing their own.

- [x] A unit-of-work helper writes the item change + Audit entry (actor, role, action, Rules Version, snapshot) in one DynamoDB transaction; either both are saved or neither
- [x] After commit, a domain event (`type`, `id`, `occurredAt`, payload) is published; publish failure is retried and lands in the dead-letter queue, never loses the saved change
- [x] Audit table is append-only (no update/delete permission for any handler)
- [x] Consumers can ignore duplicates using the event id (helper + test)
- [x] Integration tests with moto cover success, transaction conflict and publish failure

## Comments

- Done on `feat/foundation-infra`. Use `annasetu.adapters.wiring.unit_of_work().commit(changes=[Create|Update], audit=[AuditEntry], events=[DomainEvent])`; `ConflictError` → 409. Event envelope follows D84 (`eventId`, `type`, `version`, `at`, `listingId`, `entityId`, `actor`, `data`). Infra: `grant_state_changes` / `grant_event_consumer`, `EventsStack.subscribe`. Lost-event risk after commit remains until the outbox (Designed, ADR 0001).
