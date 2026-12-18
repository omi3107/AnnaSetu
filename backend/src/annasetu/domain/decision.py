"""Decision recorder: a person's "I accept" / "I reject" at any step (D6, D10, D61).

Shared by Listing confirm, Offers, pickup and delivery. Validates the Reason
rules, builds the Audit entry with a snapshot of Verdict, Safe-until and Rules
Version, and the `DecisionMade` event (D84). Pure: the caller commits both.
"""

from dataclasses import dataclass
from datetime import datetime

from annasetu.domain.audit import DECISIONS, Actor, AuditEntry
from annasetu.domain.events import DomainEvent
from annasetu.domain.safety import UNSAFE
from annasetu.domain.timefmt import iso_utc

ACCEPT, REJECT = DECISIONS
MAX_REASON_CHARS = 200
# Recorded when Safe/Caution food is accepted without a typed Reason: every
# Decision in the Audit Log carries a Reason (D61), the API only asks for one
# on reject and on Unsafe/Expired accept (api.md §1).
ACCEPTED_AS_ASSESSED = "ACCEPTED_AS_ASSESSED"
# Preset Reason codes the UI offers; anything else is free text (OTHER).
PRESET_REASONS = ("TOO_LITTLE_TIME", "CANNOT_REHEAT", "LOOKS_SPOILED", "DIET_MISMATCH")
STEPS = ("LISTING_CONFIRM", "OFFER", "PICKUP", "DELIVERY")


class DecisionError(ValueError):
    """`code` VALIDATION_FAILED / REASON_REQUIRED → 400, ACCEPT_REQUIRED → 422 (api.md §1)."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class VerdictSnapshot:
    """What the person saw when deciding."""

    verdict: str
    safe_until: datetime
    expired: bool
    rules_version: str

    def is_expired(self, now: datetime) -> bool:
        return self.expired or now >= self.safe_until

    def needs_explicit_accept(self, now: datetime) -> bool:
        return self.verdict == UNSAFE or self.is_expired(now)


@dataclass(frozen=True)
class DecisionRecord:
    audit: AuditEntry
    event: DomainEvent


def record_decision(
    *,
    step: str,
    listing_id: str,
    entity: str,
    entity_id: str,
    actor: Actor,
    decision: str | None,
    reason: str | None,
    snapshot: VerdictSnapshot,
    now: datetime,
) -> DecisionRecord:
    """`decision` None means an implicit accept (e.g. confirming Safe food)."""
    if step not in STEPS:
        raise ValueError(f"Unknown Decision step {step!r}")
    text = (reason or "").strip()
    if decision is not None and decision not in DECISIONS:
        raise DecisionError("VALIDATION_FAILED", f"decision must be one of {DECISIONS}")
    if len(text) > MAX_REASON_CHARS:
        raise DecisionError("VALIDATION_FAILED", f"Reason is at most {MAX_REASON_CHARS} characters")
    if decision == REJECT and not text:
        raise DecisionError("REASON_REQUIRED", "A reject needs a Reason")
    risky = snapshot.needs_explicit_accept(now)
    if decision != REJECT and risky and (decision != ACCEPT or not text):
        raise DecisionError(
            "ACCEPT_REQUIRED", "Unsafe or Expired food needs an explicit accept with a Reason"
        )

    final = decision or ACCEPT
    final_reason = text or ACCEPTED_AS_ASSESSED
    expired = snapshot.is_expired(now)
    snap = {
        "step": step,
        "verdict": snapshot.verdict,
        "safeUntil": iso_utc(snapshot.safe_until),
        "expired": expired,
        "rulesVersion": snapshot.rules_version,
    }
    audit = AuditEntry.create(
        listing_id=listing_id,
        entity=entity,
        entity_id=entity_id,
        action="DECISION_MADE",
        actor=actor,
        rules_version=snapshot.rules_version,
        decision=final,
        reason=final_reason,
        snapshot=snap,
        now=now,
    )
    event = DomainEvent.create(
        type="DecisionMade",
        listing_id=listing_id,
        entity_id=entity_id,
        actor=actor,
        data={
            **snap,
            "entity": entity,
            "decision": final,
            "reason": final_reason,
            "auditEntryId": audit.entry_id,
            "notifyPlatformAdmin": final == ACCEPT and risky,  # D61
        },
        now=now,
    )
    return DecisionRecord(audit=audit, event=event)
