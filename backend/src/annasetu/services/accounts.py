"""Account use cases: profile (`/me`) and the active-role check every handler runs.

A User item is created on the first `GET /me` after sign-in (D91: a new email
creates the account, with no roles). Role checks are server-side (D27, D76).
"""

import re
from collections.abc import Mapping
from datetime import datetime
from typing import Any

from annasetu.adapters.accounts import AccountStore, user_key
from annasetu.adapters.unit_of_work import ConflictError, Create, UnitOfWork, Update
from annasetu.domain.audit import Actor, AuditEntry
from annasetu.domain.permissions import (
    Access,
    Membership,
    Resource,
    can,
    resolve_active_role,
    suspension_check,
)
from annasetu.domain.roles import ActiveRole, format_active_role
from annasetu.domain.timefmt import iso_utc
from annasetu.services.errors import ServiceError

LANGUAGES = ("hi", "en")
NAME_MAX = 80
_PHONE = re.compile(r"\+?[0-9]{10,15}")
EDITABLE = ("name", "phone", "preferredLanguage", "lastActiveRole")


def _self_actor(user_id: str) -> Actor:
    # Profile changes are not done as any role.
    return Actor(user_id=user_id, role="SELF")


def _role_suspension(store: AccountStore, m: Membership) -> dict[str, Any]:
    if m.status in ("INVITED", "REMOVED"):
        return {}
    found = _suspension(store, m)
    return {"suspended": True, **found} if found else {}


def _suspension(store: AccountStore, m: Membership) -> dict[str, Any]:
    """`{suspended, statusReason}` when the role's Donor or Organization is SUSPENDED (D91)."""
    if m.status == "SUSPENDED":
        return {"statusReason": None}
    if m.role == "DONOR" and m.scope_id:
        item = store.donor(m.scope_id) or {}
        flag = item.get("status")
    elif m.role in ("ORG_ADMIN", "VOLUNTEER", "SITE_INCHARGE") and m.scope_id:
        org_id = store.site_org(m.scope_id) if m.role == "SITE_INCHARGE" else m.scope_id
        item = store.get({"pk": f"ORG#{org_id}", "sk": "PROFILE"}) or {} if org_id else {}
        flag = item.get("verificationStatus")
    else:
        return {}
    return {"statusReason": item.get("statusReason")} if flag == "SUSPENDED" else {}


def _view(
    user: Mapping[str, Any], memberships: list[Membership], store: AccountStore
) -> dict[str, Any]:
    return {
        "userId": user["userId"],
        "email": user.get("email"),
        "name": user.get("name") or "",
        "phone": user.get("phone"),
        "preferredLanguage": user.get("preferredLanguage", "en"),
        "notificationPrefs": user.get("notificationPrefs", {"email": True, "push": True}),
        "lastActiveRole": user.get("lastActiveRole"),
        "roles": [
            {
                "role": m.role,
                "scopeId": m.scope_id,
                "status": m.status,
                "onboardedAt": m.onboarded_at,
                **(_role_suspension(store, m)),
            }
            for m in memberships
            if m.status != "REMOVED"
        ],
        "version": int(user["version"]),
    }


def get_me(
    store: AccountStore, uow: UnitOfWork, *, user_id: str, email: str | None, now: datetime
) -> dict[str, Any]:
    user = store.user(user_id)
    if user is None:
        user = _create_user(store, uow, user_id=user_id, email=email, now=now)
    return _view(user, store.memberships(user_id), store)


def _create_user(
    store: AccountStore, uow: UnitOfWork, *, user_id: str, email: str | None, now: datetime
) -> dict[str, Any]:
    item = {
        "userId": user_id,
        "email": email,
        "name": "",
        "preferredLanguage": "en",
        "notificationPrefs": {"email": True, "push": True},
        "createdAt": iso_utc(now),
    }
    try:
        uow.commit(
            changes=[Create(key=user_key(user_id), item=item)],
            audit=[
                AuditEntry.create(
                    listing_id=None,
                    entity="USER",
                    entity_id=user_id,
                    action="USER_CREATED",
                    actor=_self_actor(user_id),
                    rules_version=None,
                    now=now,
                )
            ],
        )
    except ConflictError:
        pass  # a parallel first request created it
    created = store.user(user_id)
    if created is None:
        raise ServiceError(500, "INTERNAL", "Could not create the account")
    return created


def update_me(
    store: AccountStore,
    uow: UnitOfWork,
    *,
    user_id: str,
    patch: Mapping[str, Any],
    now: datetime,
) -> dict[str, Any]:
    user = store.user(user_id)
    if user is None:
        raise ServiceError(404, "NOT_FOUND", "Sign in first")
    memberships = store.memberships(user_id)
    changes = _validate_patch(patch, memberships)
    if changes:
        try:
            uow.commit(
                changes=[
                    Update(
                        key=user_key(user_id),
                        expected_version=int(user["version"]),
                        set={k: v for k, v in changes.items() if v is not None},
                        remove=[k for k, v in changes.items() if v is None],
                    )
                ],
                # Field names only: no personal data in the Audit Log.
                audit=[
                    AuditEntry.create(
                        listing_id=None,
                        entity="USER",
                        entity_id=user_id,
                        action="PROFILE_UPDATED",
                        actor=_self_actor(user_id),
                        rules_version=None,
                        snapshot={"fields": sorted(changes)},
                        now=now,
                    )
                ],
            )
        except ConflictError:
            raise ServiceError(409, "VERSION_CONFLICT", "Profile changed meanwhile") from None
        user = store.user(user_id) or user
    return _view(user, memberships, store)


def set_notification_prefs(
    store: AccountStore,
    uow: UnitOfWork,
    *,
    user_id: str,
    body: Mapping[str, Any],
    now: datetime,
) -> dict[str, Any]:
    """`PUT /me/notification-prefs {email, push}` (D90). In-app always stays on."""
    if set(body) != {"email", "push"} or not all(isinstance(body[k], bool) for k in body):
        raise ServiceError(
            400,
            "VALIDATION_FAILED",
            "Send email and push as true or false",
            {"fields": [{"field": "notificationPrefs", "code": "INVALID"}]},
        )
    user = store.user(user_id)
    if user is None:
        raise ServiceError(404, "NOT_FOUND", "Sign in first")
    prefs = {"email": body["email"], "push": body["push"]}
    try:
        uow.commit(
            changes=[
                Update(
                    key=user_key(user_id),
                    expected_version=int(user["version"]),
                    set={"notificationPrefs": prefs},
                )
            ],
            audit=[
                AuditEntry.create(
                    listing_id=None,
                    entity="USER",
                    entity_id=user_id,
                    action="NOTIFICATION_PREFS_UPDATED",
                    actor=_self_actor(user_id),
                    rules_version=None,
                    snapshot=prefs,
                    now=now,
                )
            ],
        )
    except ConflictError:
        raise ServiceError(409, "VERSION_CONFLICT", "Profile changed meanwhile") from None
    return _view(store.user(user_id) or user, store.memberships(user_id), store)


def _validate_patch(patch: Mapping[str, Any], memberships: list[Membership]) -> dict[str, Any]:
    errors: list[dict[str, str]] = []
    out: dict[str, Any] = {}
    for key, value in patch.items():
        if key not in EDITABLE:
            errors.append({"field": key, "code": "NOT_EDITABLE"})
        elif key == "name":
            name = value.strip() if isinstance(value, str) else None
            if not name or len(name) > NAME_MAX:
                errors.append({"field": key, "code": "OUT_OF_RANGE"})
            else:
                out[key] = name
        elif key == "phone":
            if value in (None, ""):
                out[key] = None
            elif isinstance(value, str) and _PHONE.fullmatch(value.replace(" ", "")):
                out[key] = value.replace(" ", "")
            else:
                errors.append({"field": key, "code": "PHONE_INVALID"})
        elif key == "preferredLanguage":
            if value in LANGUAGES:
                out[key] = value
            else:
                errors.append({"field": key, "code": "UNKNOWN_LANGUAGE"})
        elif key == "lastActiveRole":
            held = resolve_active_role(memberships, value if isinstance(value, str) else None)
            if isinstance(held, Access):
                errors.append({"field": key, "code": "ROLE_NOT_HELD"})
            else:
                out[key] = value
    if errors:
        raise ServiceError(400, "VALIDATION_FAILED", "Check the fields", {"fields": errors})
    return out


# --- Active role, checked on every request ---


def acting_role(store: AccountStore, *, user_id: str, header: str | None) -> Membership:
    """The ACTIVE (or SUSPENDED) membership `X-Active-Role` names; 403 otherwise."""
    found = resolve_active_role(store.memberships(user_id), header)
    if isinstance(found, Access):
        raise ServiceError(403, "ROLE_NOT_HELD", "You don't hold this role")
    if found.status == "INVITED":
        raise ServiceError(403, "ONBOARDING_REQUIRED", "Finish this role's setup first")
    return found


def authorize(
    user_id: str,
    membership: Membership,
    action: str,
    resource: Resource,
    *,
    donor_status: str | None = None,
    org_status: str | None = None,
) -> ActiveRole:
    """`can` + suspension rules; raises 403 with the deny code."""
    active = membership.as_active_role(user_id)
    for result in (
        can(active, action, resource),
        suspension_check(
            action,
            donor_status=donor_status,
            org_status=org_status,
            membership_status=membership.status,
        ),
    ):
        if not result.allowed:
            raise ServiceError(
                403, result.code or "NOT_YOURS", f"Not allowed as {format_active_role(active)}"
            )
    return active
