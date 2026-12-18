"""Audit Log entry: who did what, when, under which Rules Version (D5, D61, D80).

Written in the same transaction as the state change it records; never updated
or deleted (corrections are new entries, D75).
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from types import MappingProxyType
from typing import Any

from annasetu.domain.ids import new_ulid
from annasetu.domain.timefmt import epoch_ms, iso_utc, utc_now

DECISIONS = ("ACCEPT", "REJECT")


@dataclass(frozen=True)
class Actor:
    """The person (or SYSTEM) behind a change. `role` is the active role (D76)."""

    user_id: str
    role: str

    def to_dict(self) -> dict[str, str]:
        return {"userId": self.user_id, "role": self.role}


SYSTEM_ACTOR = Actor(user_id="SYSTEM", role="SYSTEM")


def _frozen(m: Mapping[str, Any] | None) -> Mapping[str, Any]:
    return MappingProxyType(dict(m or {}))


@dataclass(frozen=True)
class AuditEntry:
    entry_id: str
    at: str
    listing_id: str | None
    entity: str
    entity_id: str
    action: str
    actor: Actor
    rules_version: str | None
    from_state: str | None = None
    to_state: str | None = None
    decision: str | None = None
    reason: str | None = None
    snapshot: Mapping[str, Any] = field(default_factory=lambda: _frozen(None))
    evidence: Mapping[str, Any] = field(default_factory=lambda: _frozen(None))

    def __post_init__(self) -> None:
        for name in ("entity", "entity_id", "action"):
            if not getattr(self, name):
                raise ValueError(f"Audit entry needs {name}")
        if self.decision is not None:
            if self.decision not in DECISIONS:
                raise ValueError(f"decision must be one of {DECISIONS}")
            if not (self.reason and self.reason.strip()):
                raise ValueError("Every Decision needs a reason (D10, D61)")

    @classmethod
    def create(
        cls,
        *,
        listing_id: str | None,
        entity: str,
        entity_id: str,
        action: str,
        actor: Actor,
        rules_version: str | None,
        from_state: str | None = None,
        to_state: str | None = None,
        decision: str | None = None,
        reason: str | None = None,
        snapshot: Mapping[str, Any] | None = None,
        evidence: Mapping[str, Any] | None = None,
        now: datetime | None = None,
    ) -> "AuditEntry":
        """`rules_version` is required: pass None only when no rules were applied."""
        moment = now or utc_now()
        return cls(
            entry_id=new_ulid(now_ms=epoch_ms(moment)),
            at=iso_utc(moment),
            listing_id=listing_id,
            entity=entity,
            entity_id=entity_id,
            action=action,
            actor=actor,
            rules_version=rules_version,
            from_state=from_state,
            to_state=to_state,
            decision=decision,
            reason=reason,
            snapshot=_frozen(snapshot),
            evidence=_frozen(evidence),
        )
