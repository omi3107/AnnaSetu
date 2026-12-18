"""Platform Admin lists and status changes (accounts-roles 06; D14, D91; Stubbed).

Donors are `ACTIVE | SUSPENDED`; Organizations `PENDING | VERIFIED | SUSPENDED`.
A suspended Donor or Organization can't start new actions (`403 SUSPENDED`);
running Jobs may finish. Every change is in the Audit Log with its Reason.
"""

from collections.abc import Mapping
from datetime import datetime
from typing import Any

from annasetu.adapters.accounts import AccountStore
from annasetu.adapters.unit_of_work import ConflictError, UnitOfWork, Update
from annasetu.domain.audit import Actor, AuditEntry
from annasetu.domain.permissions import Membership, Resource
from annasetu.domain.timefmt import iso_utc
from annasetu.services.accounts import authorize
from annasetu.services.errors import ServiceError

KINDS = {
    "donors": {
        "prefix": "DONOR",
        "id": "donorId",
        "field": "status",
        "statuses": ("ACTIVE", "SUSPENDED"),
        "action": "DONOR_STATUS_CHANGE",
        "entity": "DONOR",
    },
    "orgs": {
        "prefix": "ORG",
        "id": "orgId",
        "field": "verificationStatus",
        "statuses": ("PENDING", "VERIFIED", "SUSPENDED"),
        "action": "ORG_STATUS_CHANGE",
        "entity": "ORG",
    },
}
REASON_MAX = 500
_LIST_FIELDS = {
    "donors": ("donorId", "donorType", "businessName", "fssaiNumber", "licensedCaterer"),
    "orgs": ("orgId", "name", "orgType", "fssaiNumber", "fssaiExpiry", "facilities", "city"),
}


def _kind(kind: str) -> Mapping[str, Any]:
    if kind not in KINDS:
        raise ServiceError(404, "NOT_FOUND", "No such list")
    return KINDS[kind]


def _row(kind: str, item: Mapping[str, Any]) -> dict[str, Any]:
    spec = KINDS[kind]
    row = {k: item.get(k) for k in _LIST_FIELDS[kind] if item.get(k) is not None}
    row["status"] = item.get(spec["field"]) or spec["statuses"][0]
    row["statusReason"] = item.get("statusReason")
    return row


def list_status(
    store: AccountStore, *, user_id: str, membership: Membership, kind: str, status: str | None
) -> dict[str, Any]:
    """`GET /admin/{donors|orgs}?status=`: newest first by id (ULIDs sort by time)."""
    spec = _kind(kind)
    authorize(user_id, membership, spec["action"], Resource())
    if status and status not in spec["statuses"]:
        raise ServiceError(
            400,
            "VALIDATION_FAILED",
            "Unknown status",
            {"fields": [{"field": "status", "code": "UNKNOWN_VALUE"}]},
        )
    rows = [_row(kind, i) for i in store.profiles(spec["prefix"])]
    rows = [r for r in rows if not status or r["status"] == status]
    rows.sort(key=lambda r: r.get(spec["id"]) or "", reverse=True)
    return {"items": rows}


def set_status(
    store: AccountStore,
    uow: UnitOfWork,
    *,
    user_id: str,
    membership: Membership,
    kind: str,
    entity_id: str,
    body: Mapping[str, Any],
    now: datetime,
) -> dict[str, Any]:
    """`POST /admin/{donors|orgs}/{id}/status {status, reason}`; Reason required to suspend."""
    spec = _kind(kind)
    active = authorize(user_id, membership, spec["action"], Resource())
    status = body.get("status")
    reason = body.get("reason").strip() if isinstance(body.get("reason"), str) else ""
    errors = []
    if status not in spec["statuses"]:
        errors.append({"field": "status", "code": "UNKNOWN_VALUE"})
    if status == "SUSPENDED" and not reason:
        errors.append({"field": "reason", "code": "REASON_REQUIRED"})
    if len(reason) > REASON_MAX:
        errors.append({"field": "reason", "code": "OUT_OF_RANGE"})
    if errors:
        raise ServiceError(400, "VALIDATION_FAILED", "Check the fields", {"fields": errors})
    key = {"pk": f"{spec['prefix']}#{entity_id}", "sk": "PROFILE"}
    item = store.get(key)
    if item is None:
        raise ServiceError(404, "NOT_FOUND", "Not found")
    before = item.get(spec["field"]) or spec["statuses"][0]
    set_: dict[str, Any] = {spec["field"]: status, "statusChangedAt": iso_utc(now)}
    remove: list[str] = []
    if reason:
        set_["statusReason"] = reason
    else:
        remove.append("statusReason")
    try:
        uow.commit(
            changes=[
                Update(key=key, expected_version=int(item["version"]), set=set_, remove=remove)
            ],
            audit=[
                AuditEntry.create(
                    listing_id=None,
                    entity=spec["entity"],
                    entity_id=entity_id,
                    action=f"{spec['entity']}_STATUS_CHANGED",
                    actor=Actor(user_id=user_id, role=active.role),
                    rules_version=None,
                    from_state=before,
                    to_state=status,
                    reason=reason or None,
                    now=now,
                )
            ],
        )
    except ConflictError:
        raise ServiceError(409, "VERSION_CONFLICT", "Changed meanwhile; refresh") from None
    return _row(kind, store.get(key) or item)
