# 0004 · Offer timers on EventBridge Scheduler, not one Step Functions workflow per Share

Status: Accepted · 2026-12-18 · Revises the Share workflow in `docs/specs/matching-offers.md`, D80 (Step Functions per Share), `docs/architecture.md` §4.5

## Context
The spec planned one Step Functions Standard workflow per Share: send the Offer, wait for a callback token or the Reply Window, remind at half, then accept / replan. The only waits are two fixed times (reminder, timeout); the decisions themselves come from REST calls that already use a conditional write on the Share (first accept wins). Spoilage Clock alerts already use one-time EventBridge Scheduler schedules with a tested adapter (D85, food-safety 04).

## Decision
- The matching use case writes the Share as Offered and creates two one-time schedules per Share in its own group: `offer-<shareId>-REMIND` at half the Reply Window and `offer-<shareId>-TIMEOUT` at `replyBy`. Both invoke one offer-timer Lambda.
- Accept / reject / withdraw delete the Share's schedules after the commit. A timer that fires late or twice is harmless: it acts only while the Share is still Offered (conditional write), otherwise it does nothing.
- An accept after `replyBy` is refused (`409 SHARE_NOT_OFFERED`) even if the timeout has not fired yet.
- No task tokens are stored on the Share (`workflowExecutionArn`, `taskToken` stay unused).

## Consequences
- No state machines to build, deploy or test; one Scheduler pattern for every timer. Cheaper (no state transitions per Share).
- Workflow paths are tested by calling the timer handler directly with a fake scheduler.
- Retries and ordering live in our code (conditional writes), not in Step Functions; a lost TIMEOUT schedule is recovered when the Site's inbox loads: Offers past `replyBy` + `lostTimerGraceSeconds` (Match Rules) go through the same timeout path (added 2026-12-19). Scheduler retries failed invocations (default policy) and the Lambda is idempotent.
