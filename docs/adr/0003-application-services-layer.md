# 0003 · Application services between handlers and the domain

Status: Accepted · 2026-12-18 · Extends the CLAUDE.md layout (`domain/`, `handlers/`, `adapters/`, `config/`)

## Context
Food safety use cases (confirm, Reassessment, clock alerts) load a Listing, call the pure domain, commit state + Audit via the unit of work, publish events and touch the Scheduler. The same use case is reached from more than one entry point (REST confirm, pickup API, Scheduler target), and the REST routes cannot be finished yet (sign-in and drafts come later). Putting this logic in Lambda handlers would duplicate it and tie tests to API Gateway events.

## Decision
Add `backend/src/annasetu/services/`: one module per feature (`services/food_safety.py`). A service takes adapters as arguments (unit of work, stores, scheduler), calls `domain/`, and raises `ServiceError(status, code)` or domain errors that handlers map to the api.md error shape. Handlers stay thin: parse the request, check auth and role, call one service function, format the response.

## Consequences
- Use cases are integration-tested with moto and fakes, without HTTP events.
- `domain/` stays pure; services may import adapters, never the other way round.
- One more folder to know; later features follow the same pattern.
