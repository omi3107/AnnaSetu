"""Domain events published after a committed state change (D84, ADR 0001).

Envelope: `{ eventId, type, version, at, listingId, entityId, actor, data }`.
Consumers are idempotent on `eventId`.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from types import MappingProxyType
from typing import Any

from annasetu.domain.audit import Actor
from annasetu.domain.ids import new_ulid
from annasetu.domain.timefmt import epoch_ms, iso_utc, utc_now

ENVELOPE_VERSION = 1
_PASCAL = re.compile(r"[A-Z][a-z0-9]+(?:[A-Z][a-z0-9]+)*")


@dataclass(frozen=True)
class DomainEvent:
    event_id: str
    type: str
    at: str
    listing_id: str | None
    entity_id: str | None
    actor: Actor
    data: Mapping[str, Any] = field(default_factory=lambda: MappingProxyType({}))
    version: int = ENVELOPE_VERSION

    def __post_init__(self) -> None:
        if not _PASCAL.fullmatch(self.type or ""):
            raise ValueError(f"Event type must be PascalCase, e.g. ShareAccepted: {self.type!r}")
        if not self.event_id:
            raise ValueError("Event needs an eventId")

    @classmethod
    def create(
        cls,
        *,
        type: str,  # noqa: A002 - matches the envelope field
        listing_id: str | None,
        entity_id: str | None,
        actor: Actor,
        data: Mapping[str, Any] | None = None,
        now: datetime | None = None,
        event_id: str | None = None,
    ) -> "DomainEvent":
        moment = now or utc_now()
        return cls(
            event_id=event_id or new_ulid(now_ms=epoch_ms(moment)),
            type=type,
            at=iso_utc(moment),
            listing_id=listing_id,
            entity_id=entity_id,
            actor=actor,
            data=MappingProxyType(dict(data or {})),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "eventId": self.event_id,
            "type": self.type,
            "version": self.version,
            "at": self.at,
            "listingId": self.listing_id,
            "entityId": self.entity_id,
            "actor": self.actor.to_dict(),
            "data": dict(self.data),
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> "DomainEvent":
        actor = raw["actor"]
        return cls(
            event_id=raw["eventId"],
            type=raw["type"],
            version=raw.get("version", ENVELOPE_VERSION),
            at=raw["at"],
            listing_id=raw.get("listingId"),
            entity_id=raw.get("entityId"),
            actor=Actor(user_id=actor["userId"], role=actor["role"]),
            data=MappingProxyType(dict(raw.get("data") or {})),
        )
