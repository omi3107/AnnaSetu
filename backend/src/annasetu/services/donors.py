"""Donor sign-up and terms (accounts-roles 03; D15, D18, D70, D76, D91).

Sign-up makes the Donor profile and an ACTIVE `DONOR` RoleMembership in one
transaction: a Donor can list as soon as the licence format check passes.
"""

from collections.abc import Mapping
from datetime import datetime
from typing import Any

from annasetu.adapters.accounts import AccountStore, user_key
from annasetu.adapters.notification_store import member_index
from annasetu.adapters.unit_of_work import ConflictError, Create, UnitOfWork, Update
from annasetu.config.loader import VersionedConfig
from annasetu.domain.audit import Actor, AuditEntry
from annasetu.domain.ids import new_ulid
from annasetu.domain.onboarding import DonorSignUp, DonorTypes, Field, validate_donor_signup
from annasetu.domain.permissions import Membership
from annasetu.domain.timefmt import iso_utc
from annasetu.services.accounts import get_me
from annasetu.services.errors import ServiceError, validation_failed


def donor_key(donor_id: str) -> dict[str, str]:
    return {"pk": f"DONOR#{donor_id}", "sk": "PROFILE"}


def current_terms(terms: VersionedConfig, language: str | None = None) -> dict[str, Any]:
    """`GET /terms/current`: version + text (both languages unless one is asked for)."""
    text = terms.data["text"]
    if language in text:
        text = {language: text[language]}
    return {"version": terms.version, "text": text}


def _text(value: Any) -> str | None:
    return value.strip() if isinstance(value, str) and value.strip() else None


def _caterer(value: Any) -> dict[str, str] | None:
    if not isinstance(value, Mapping):
        return None
    return {
        "name": _text(value.get("name")) or "",
        "fssaiNumber": _text(value.get("fssaiNumber")) or "",
    }


def _address(value: Any) -> dict[str, Any] | None:
    if not isinstance(value, Mapping):
        return None
    return {k: value.get(k) for k in ("text", "lat", "lng", "area", "city")}


def sign_up(
    store: AccountStore,
    uow: UnitOfWork,
    *,
    user_id: str,
    email: str | None,
    body: Mapping[str, Any],
    now: datetime,
    types: DonorTypes,
    terms: VersionedConfig,
) -> dict[str, Any]:
    """`POST /me/roles/donor`: validate, then create Donor + ACTIVE membership (criteria 3–5)."""
    user = store.user(user_id)
    if user is None:
        get_me(store, uow, user_id=user_id, email=email, now=now)
        user = store.user(user_id) or {}
    if any(m.role == "DONOR" and m.status != "REMOVED" for m in store.memberships(user_id)):
        raise ServiceError(409, "ALREADY_DONOR", "You are already a Donor")

    form = DonorSignUp(
        donor_type=str(body.get("donorType") or ""),
        business_name=_text(body.get("businessName")) or "",
        fssai_number=_text(body.get("fssaiNumber")),
        licensed_caterer=_caterer(body.get("licensedCaterer")),
        pickup_address=_address(body.get("pickupAddress")),
        terms_version=str(body.get("termsVersion") or ""),
    )
    errors = validate_donor_signup(form, types, terms.version)
    if errors:
        raise validation_failed(errors)

    donor_id = new_ulid()
    at = iso_utc(now)
    profile: dict[str, Any] = {
        "donorId": donor_id,
        "donorType": form.donor_type,
        "businessName": form.business_name,
        "pickupAddress": form.pickup_address,
        "termsVersion": terms.version,
        "termsAcceptedAt": at,
        "status": "ACTIVE",
        "createdAt": at,
        "createdBy": user_id,
    }
    if form.fssai_number:
        profile["fssaiNumber"] = form.fssai_number
    rule = types.licence_rules[form.donor_type]
    # Keep the caterer only when it is the licence in use (D15, D70).
    if form.licensed_caterer and (rule == "CATERER" or (rule != "OWN" and not form.fssai_number)):
        profile["licensedCaterer"] = form.licensed_caterer
    role = f"DONOR:{donor_id}"
    try:
        uow.commit(
            changes=[
                Create(key=donor_key(donor_id), item=profile),
                Create(
                    key={"pk": f"USER#{user_id}", "sk": f"ROLE#DONOR#{donor_id}"},
                    item={
                        "status": "ACTIVE",
                        "onboardedAt": at,
                        **member_index("DONOR", donor_id, user_id),
                    },
                ),
                # Version check on the User: two parallel sign-ups can't both succeed.
                Update(
                    key=user_key(user_id),
                    expected_version=int(user["version"]),
                    set={"lastActiveRole": role},
                ),
            ],
            audit=[
                AuditEntry.create(
                    listing_id=None,
                    entity="DONOR",
                    entity_id=donor_id,
                    action="DONOR_SIGNED_UP",
                    actor=Actor(user_id=user_id, role=role),
                    rules_version=terms.version,
                    snapshot={"donorType": form.donor_type},
                    now=now,
                )
            ],
        )
    except ConflictError:
        raise ServiceError(409, "VERSION_CONFLICT", "Sign-up already in progress") from None
    me = get_me(store, uow, user_id=user_id, email=email, now=now)
    return {"donor": store.donor(donor_id), "me": me}


def accept_terms(
    store: AccountStore,
    uow: UnitOfWork,
    *,
    user_id: str,
    membership: Membership,
    body: Mapping[str, Any],
    now: datetime,
    terms: VersionedConfig,
) -> dict[str, Any]:
    """`POST /me/terms {version}`: the acting Donor accepts the current terms (D91)."""
    if membership.role != "DONOR" or not membership.scope_id:
        raise ServiceError(403, "WRONG_ROLE", "Only a Donor accepts these terms")
    if body.get("version") != terms.version:
        raise validation_failed([Field("version", "TERMS_NOT_CURRENT")])
    donor = store.donor(membership.scope_id)
    if donor is None:
        raise ServiceError(403, "ONBOARDING_REQUIRED", "Finish the Donor sign-up first")
    if donor.get("termsVersion") != terms.version:
        try:
            uow.commit(
                changes=[
                    Update(
                        key=donor_key(membership.scope_id),
                        expected_version=int(donor["version"]),
                        set={"termsVersion": terms.version, "termsAcceptedAt": iso_utc(now)},
                    )
                ],
                audit=[
                    AuditEntry.create(
                        listing_id=None,
                        entity="DONOR",
                        entity_id=membership.scope_id,
                        action="TERMS_ACCEPTED",
                        actor=Actor(user_id=user_id, role=f"DONOR:{membership.scope_id}"),
                        rules_version=terms.version,
                        now=now,
                    )
                ],
            )
        except ConflictError:
            raise ServiceError(409, "VERSION_CONFLICT", "Donor changed meanwhile") from None
    return {"termsVersion": terms.version}
