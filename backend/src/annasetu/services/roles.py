"""Invited-role onboarding and Volunteer settings (accounts-roles 04, 05; D20, D88, D91).

An INVITED Site In-charge or Volunteer finishes their details once; the
RoleMembership then becomes ACTIVE. Volunteers also keep vehicle, usual Plates,
availability and the one-screen training (Stubbed, D20).
"""

from collections.abc import Mapping
from datetime import datetime
from typing import Any

from annasetu.adapters.accounts import AccountStore, user_key
from annasetu.adapters.notification_store import member_index
from annasetu.adapters.unit_of_work import ConflictError, Create, UnitOfWork, Update
from annasetu.domain.audit import Actor, AuditEntry
from annasetu.domain.onboarding import Field, validate_site_incharge, validate_volunteer
from annasetu.domain.permissions import Membership, Resource
from annasetu.domain.timefmt import iso_utc
from annasetu.services.accounts import authorize, get_me
from annasetu.services.errors import ServiceError, validation_failed

ONBOARDED_BY_INVITE = ("SITE_INCHARGE", "VOLUNTEER")


def membership_key(user_id: str, role: str, scope_id: str) -> dict[str, str]:
    return {"pk": f"USER#{user_id}", "sk": f"ROLE#{role}#{scope_id}"}


def volunteer_key(org_id: str, user_id: str) -> dict[str, str]:
    return {"pk": f"ORG#{org_id}", "sk": f"VOL#{user_id}"}


def _audit(
    action: str, user_id: str, role: str, entity: str, entity_id: str, now: datetime, **snap: Any
) -> AuditEntry:
    return AuditEntry.create(
        listing_id=None,
        entity=entity,
        entity_id=entity_id,
        action=action,
        actor=Actor(user_id=user_id, role=role),
        rules_version=None,
        snapshot=snap or None,
        now=now,
    )


def _availability(org_id: str, user_id: str, available: bool) -> tuple[dict, list[str]]:
    """Sparse GSI5 lists only available Volunteers of an Org (data-model §3.1)."""
    if available:
        return {"gsi5pk": f"ORG#{org_id}#AVAILABLE", "gsi5sk": f"VOL#{user_id}"}, []
    return {}, ["gsi5pk", "gsi5sk"]


def _volunteer_fields(body: Mapping[str, Any], vehicles: Mapping[str, int]) -> dict[str, Any]:
    vehicle = body.get("vehicle")
    plates = body.get("capacityPlates")
    if plates is None and vehicle in vehicles:
        plates = vehicles[vehicle]  # prefilled by vehicle (D88)
    errors = validate_volunteer(
        vehicle=str(vehicle or ""), capacity_plates=plates, vehicles=vehicles
    )
    if errors:
        raise validation_failed(errors)
    return {"vehicle": vehicle, "capacityPlates": plates}


def onboard(
    store: AccountStore,
    uow: UnitOfWork,
    *,
    user_id: str,
    email: str | None,
    role: str,
    scope_id: str,
    body: Mapping[str, Any],
    now: datetime,
    vehicles: Mapping[str, int],
) -> dict[str, Any]:
    """`POST /me/roles/{role}/{scopeId}/onboard`: INVITED → ACTIVE (criterion 7)."""
    if role not in ONBOARDED_BY_INVITE:
        raise ServiceError(400, "VALIDATION_FAILED", "This role has its own sign-up")
    member = store.get(membership_key(user_id, role, scope_id))
    if member is None or member.get("status") == "REMOVED":
        raise ServiceError(403, "ROLE_NOT_HELD", "You were not invited to this role")
    if member.get("status") != "INVITED":
        raise ServiceError(409, "ALREADY_ONBOARDED", "This role is already set up")
    user = store.user(user_id)
    if user is None:
        get_me(store, uow, user_id=user_id, email=email, now=now)
        user = store.user(user_id) or {}

    at = iso_utc(now)
    active = f"{role}:{scope_id}"
    changes: list[Create | Update] = []
    user_set: dict[str, Any] = {"lastActiveRole": active}
    if role == "VOLUNTEER":
        fields = _volunteer_fields(body, vehicles)
        trained = body.get("trainingCompleted") is True
        profile = {"userId": user_id, "orgId": scope_id, **fields, "available": False}
        if trained:
            profile["trainingCompletedAt"] = at
        changes.append(Create(key=volunteer_key(scope_id, user_id), item=profile))
    else:
        name = body.get("name") if isinstance(body.get("name"), str) else user.get("name")
        phone = body.get("phone") if isinstance(body.get("phone"), str) else user.get("phone")
        errors = validate_site_incharge(name=name, phone=phone, email=user.get("email") or email)
        if errors:
            raise validation_failed(errors)
        user_set["name"] = name.strip()
        if phone:
            user_set["phone"] = phone.replace(" ", "")
    changes += [
        Update(
            key=membership_key(user_id, role, scope_id),
            expected_version=int(member["version"]),
            set={"status": "ACTIVE", "onboardedAt": at, **member_index(role, scope_id, user_id)},
            expect={"status": "INVITED"},
        ),
        Update(key=user_key(user_id), expected_version=int(user["version"]), set=user_set),
    ]
    try:
        uow.commit(
            changes=changes,
            audit=[
                _audit("ROLE_ONBOARDED", user_id, active, "USER", user_id, now, invitedRole=role)
            ],
        )
    except ConflictError:
        raise ServiceError(409, "VERSION_CONFLICT", "Changed meanwhile; try again") from None
    return get_me(store, uow, user_id=user_id, email=email, now=now)


# --- Volunteer settings (ticket 05) ---


def _volunteer(store: AccountStore, user_id: str, membership: Membership) -> dict[str, Any]:
    authorize(
        user_id,
        membership,
        "AVAILABILITY_TOGGLE",
        Resource(user_id=user_id, org_ids={membership.scope_id or ""}),
    )
    profile = store.get(volunteer_key(membership.scope_id or "", user_id))
    if profile is None:
        raise ServiceError(403, "ONBOARDING_REQUIRED", "Finish Volunteer setup first")
    return profile


def volunteer_view(profile: Mapping[str, Any]) -> dict[str, Any]:
    keep = ("userId", "orgId", "vehicle", "capacityPlates", "available", "trainingCompletedAt")
    return {k: profile.get(k) for k in keep}


def get_volunteer(store: AccountStore, *, user_id: str, membership: Membership) -> dict[str, Any]:
    return volunteer_view(_volunteer(store, user_id, membership))


def update_volunteer(
    store: AccountStore,
    uow: UnitOfWork,
    *,
    user_id: str,
    membership: Membership,
    body: Mapping[str, Any],
    now: datetime,
    vehicles: Mapping[str, int],
) -> dict[str, Any]:
    """`PATCH /volunteers/me {available?, vehicle?, capacityPlates?}`."""
    profile = _volunteer(store, user_id, membership)
    org_id = membership.scope_id or ""
    unknown = [k for k in body if k not in ("available", "vehicle", "capacityPlates")]
    if unknown:
        raise validation_failed([Field(k, "NOT_EDITABLE") for k in unknown])
    set_: dict[str, Any] = {}
    remove: list[str] = []
    if "vehicle" in body or "capacityPlates" in body:
        merged = {
            "vehicle": body.get("vehicle", profile.get("vehicle")),
            "capacityPlates": body.get("capacityPlates", int(profile["capacityPlates"])),
        }
        if "vehicle" in body and "capacityPlates" not in body:
            merged["capacityPlates"] = None  # new vehicle → its default
        set_.update(_volunteer_fields(merged, vehicles))
    if "available" in body:
        if not isinstance(body["available"], bool):
            raise validation_failed([Field("available", "OUT_OF_RANGE")])
        set_["available"] = body["available"]
        extra, remove = _availability(org_id, user_id, body["available"])
        set_.update(extra)
    if set_:
        try:
            uow.commit(
                changes=[
                    Update(
                        key=volunteer_key(org_id, user_id),
                        expected_version=int(profile["version"]),
                        set=set_,
                        remove=remove,
                    )
                ],
                audit=[
                    _audit(
                        "VOLUNTEER_UPDATED",
                        user_id,
                        f"VOLUNTEER:{org_id}",
                        "VOLUNTEER",
                        user_id,
                        now,
                        fields=sorted(body),
                    )
                ],
            )
        except ConflictError:
            raise ServiceError(409, "VERSION_CONFLICT", "Changed meanwhile; try again") from None
    return get_volunteer(store, user_id=user_id, membership=membership)


def complete_training(
    store: AccountStore, uow: UnitOfWork, *, user_id: str, membership: Membership, now: datetime
) -> dict[str, Any]:
    """`POST /volunteers/me/training-complete` (Stubbed one-screen training, D20)."""
    profile = _volunteer(store, user_id, membership)
    org_id = membership.scope_id or ""
    if not profile.get("trainingCompletedAt"):
        try:
            uow.commit(
                changes=[
                    Update(
                        key=volunteer_key(org_id, user_id),
                        expected_version=int(profile["version"]),
                        set={"trainingCompletedAt": iso_utc(now)},
                    )
                ],
                audit=[
                    _audit(
                        "TRAINING_COMPLETED",
                        user_id,
                        f"VOLUNTEER:{org_id}",
                        "VOLUNTEER",
                        user_id,
                        now,
                    )
                ],
            )
        except ConflictError:
            raise ServiceError(409, "VERSION_CONFLICT", "Changed meanwhile; try again") from None
    return get_volunteer(store, user_id=user_id, membership=membership)
