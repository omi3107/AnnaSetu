# 0002 · Separate `connections` table for WebSocket state

Status: Accepted · 2026-12-18 · Revises D82 ("Connections + notifications live in `core`")

## Context
D82 put WebSocket Connections in the `core` table. `architecture.md` §4/§6 and ticket foundation/05 already list a separate connections table. Connections and Subscriptions are short-lived (minutes to 24 h), written on every connect, subscribe and disconnect. In `core` they would flood the Streams feed that the Impact aggregator reads, and fan-out by Listing/Job would need extra GSIs on `core`.

## Decision
A separate `connections` table (`pk`/`sk`, TTL on `ttl`, no Streams):

| Item | pk | sk | Other |
|---|---|---|---|
| Connection | `CONN#<connectionId>` | `META` | `connectionId`, `userId`, `role`, `scopeId`, `connectedAt`, `ttl` (+24 h) |
| Subscription | `SUB#LST#<listingId>` or `SUB#JOB#<jobId>` | `CONN#<connectionId>` | `connectionId`, `ttl` (same as the Connection) |

GSIs (keys only): `byConnection` (`connectionId`, `pk`) to clean up one connection; `byUser` (`userId`, `connectionId`, sparse: Connection items only) to push to a user. Notifications stay in `core`.

## Consequences
- Streams on `core` carry only business changes.
- Push to a Listing/Job is one query on `SUB#…`.
- One more table; stale rows expire by TTL even if `$disconnect` never runs.
