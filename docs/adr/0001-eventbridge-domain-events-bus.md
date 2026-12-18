# 0001 · EventBridge domain events bus

Status: Accepted · 2026-12-18 · Decision D84 (revises D80)

## Context
D80 had handlers call the Notifier and other consumers directly. Each new consumer (notifications, workflows, impact, later Pre-Pledge and complaints) meant editing every handler that triggers it.

## Decision
Handlers publish domain events (`ShareAccepted`, `JobDelivered`, …) to a custom EventBridge bus `annasetu-domain` after the DynamoDB transaction commits. Consumers subscribe with EventBridge rules and are idempotent on `eventId`. Failures go to an SQS dead-letter queue. Commands stay REST; Step Functions still runs Offer wait/timeout.

## Consequences
- New consumers are added without touching producers; Designed features plug in later.
- One more moving part, and delivery is asynchronous (notifications arrive a moment after the state change).
- Risk: an event can be lost if publishing fails after commit. Demo: retry + alarm. Production: transactional outbox (Streams → EventBridge Pipes).
