"""How an AuditEntry is stored in the `audit` table (data-model §3.2)."""

from typing import Any

from annasetu.domain.audit import AuditEntry


def audit_key(entry: AuditEntry) -> dict[str, str]:
    subject = f"LST#{entry.listing_id}" if entry.listing_id else f"{entry.entity}#{entry.entity_id}"
    return {"pk": subject, "sk": f"{entry.at}#{entry.entry_id}"}


def audit_item(entry: AuditEntry) -> dict[str, Any]:
    return {
        **audit_key(entry),
        "byActorPk": f"USER#{entry.actor.user_id}",
        "byActorSk": entry.at,
        "entryId": entry.entry_id,
        "at": entry.at,
        "listingId": entry.listing_id,
        "entity": entry.entity,
        "entityId": entry.entity_id,
        "action": entry.action,
        "fromState": entry.from_state,
        "toState": entry.to_state,
        "actorUserId": entry.actor.user_id,
        "actorRole": entry.actor.role,
        "decision": entry.decision,
        "reason": entry.reason,
        "rulesVersion": entry.rules_version,
        "snapshot": dict(entry.snapshot) or None,
        "evidence": dict(entry.evidence) or None,
    }
