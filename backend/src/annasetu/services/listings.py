"""Draft Listing use cases: create, edit by hand, read, photo uploads, confirm, label.

The typed form (speak-to-list 02) is the path that always works, even when voice
or AI fails. A draft is the Donor's private working state: edits are saved
without audit entries (D96); the Audit Log starts at confirm. Drafts expire 24 h
after creation via DynamoDB TTL (D86, criterion 15).
"""

from collections.abc import Callable, Mapping
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

from annasetu.adapters.accounts import AccountStore
from annasetu.adapters.listing_store import ListingRecord, ListingStore, listing_key
from annasetu.adapters.media import UPLOAD_EXPIRES_S, MediaStore
from annasetu.adapters.unit_of_work import ConflictError, Create, UnitOfWork
from annasetu.domain.access import ListingView
from annasetu.domain.audit import Actor, AuditEntry
from annasetu.domain.ids import new_ulid
from annasetu.domain.intake import (
    ConfirmDraft,
    IntakeRules,
    default_pickup_window,
    validate_for_confirm,
)
from annasetu.domain.onboarding import DonorTypes, Field, address_errors, terms_acceptance_needed
from annasetu.domain.permissions import Membership, Resource
from annasetu.domain.roles import ActiveRole, format_active_role
from annasetu.domain.safety import SafetyRules
from annasetu.domain.timefmt import iso_utc
from annasetu.services import food_safety
from annasetu.services.accounts import authorize
from annasetu.services.errors import ServiceError

MAX_DISHES = 20
MAX_PLATES = 10_000
NAME_MAX = 80
MAX_PHOTO_BYTES = 5 * 1024 * 1024
DIETS = ("VEG", "NON_VEG", "JAIN")
PHOTO_TYPES = {"image/jpeg": "jpg", "image/webp": "webp", "image/png": "png"}
EDITABLE = (
    "plates",
    "originalQuantity",
    "cookedAt",
    "cookedAtUnknown",
    "holdingState",
    "servedOrDisplayed",
    "pickupWindow",
    "pickupAddress",
    "photoKeys",
    "catererLicence",
    "dishes",
)
_INTERNAL = ("pk", "sk", "gsi1pk", "gsi1sk", "ttl", "assessment")


def _fail(fields: list[Field], status: int = 400) -> ServiceError:
    return ServiceError(
        status,
        "VALIDATION_FAILED",
        "Some fields need fixing",
        {"fields": [f.to_dict() for f in fields]},
    )


def _epoch(dt: datetime) -> int:
    return int(dt.timestamp())


def _expired(record: ListingRecord, now: datetime) -> bool:
    ttl = record.meta.get("ttl")
    return record.meta.get("state") == "DRAFT" and ttl is not None and int(ttl) <= _epoch(now)


def _load(store: ListingStore, listing_id: str, now: datetime) -> ListingRecord:
    record = store.load(listing_id)
    if record is None:
        raise ServiceError(404, "NOT_FOUND", "Listing not found")
    if _expired(record, now):  # TTL deletion can lag up to a few days
        raise ServiceError(404, "DRAFT_EXPIRED", "This draft expired")
    return record


def _donor(accounts: AccountStore, membership: Membership) -> dict[str, Any]:
    donor = accounts.donor(membership.scope_id or "") if membership.role == "DONOR" else None
    if donor is None:
        raise ServiceError(403, "ONBOARDING_REQUIRED", "Finish the Donor sign-up first")
    return donor


def own_draft(
    accounts: AccountStore,
    store: ListingStore,
    listing_id: str,
    *,
    user_id: str,
    membership: Membership,
    action: str,
    now: datetime,
) -> tuple[ListingRecord, dict[str, Any], ActiveRole]:
    record = _load(store, listing_id, now)
    donor = _donor(accounts, membership)
    active = authorize(
        user_id,
        membership,
        action,
        Resource(donor_id=record.meta.get("donorId")),
        donor_status=donor.get("status"),
    )
    return record, donor, active


def whole(value: Any) -> Any:
    """DynamoDB returns numbers as Decimal; Plates are whole numbers."""
    if isinstance(value, Decimal) and value == value.to_integral_value():
        return int(value)
    return value


def problems(
    record: ListingRecord, donor: Mapping[str, Any], intake: IntakeRules, types: DonorTypes
) -> list[Field]:
    """What still blocks confirm (criterion 9)."""
    meta = record.meta
    return validate_for_confirm(
        ConfirmDraft(
            photo_keys=meta.get("photoKeys") or [],
            dishes=record.dishes,
            plates=whole(meta.get("plates")),
            caterer_licence=meta.get("catererLicence"),
        ),
        intake,
        licence_rule=types.licence_rules.get(donor.get("donorType", ""), "OWN"),
        donor_fssai=donor.get("fssaiNumber"),
    )


def view(record: ListingRecord, *, full_address: bool = True) -> dict[str, Any]:
    """The Listing as the API returns it. Without `full_address` only area/city show (D27)."""
    out = {k: v for k, v in record.meta.items() if k not in _INTERNAL}
    if record.meta.get("ttl") is not None:
        out["expiresAt"] = iso_utc(datetime.fromtimestamp(int(record.meta["ttl"]), tz=UTC))
    if not full_address and out.get("pickupAddress"):
        address = out["pickupAddress"]
        out["pickupAddress"] = {"area": address.get("area"), "city": address.get("city")}
    out["dishes"] = sorted(
        ({k: v for k, v in d.items() if k not in ("pk", "sk")} for d in record.dishes),
        key=lambda d: d["dishId"],
    )
    return out


# --- Create ---


def create_draft(
    accounts: AccountStore,
    store: ListingStore,
    uow: UnitOfWork,
    *,
    user_id: str,
    membership: Membership,
    idempotency_key: str | None,
    now: datetime,
    intake: IntakeRules,
) -> dict[str, Any]:
    """New DRAFT with pickup address and caterer licence copied from the Donor profile."""
    donor = _donor(accounts, membership)
    donor_id = membership.scope_id or ""
    active = authorize(
        user_id,
        membership,
        "LISTING_CREATE",
        Resource(donor_id=donor_id),
        donor_status=donor.get("status"),
    )
    idem_key = {"pk": f"IDEM#{user_id}", "sk": f"POST /listings#{idempotency_key}"}
    if idempotency_key:
        earlier = store.get(idem_key)
        if earlier:
            return view(_load(store, earlier["listingId"], now))

    listing_id = new_ulid()
    start, end = default_pickup_window(now, None, intake)
    created_at = iso_utc(now)
    expires = _epoch(now + timedelta(hours=intake.draft_ttl_hours))
    meta: dict[str, Any] = {
        "listingId": listing_id,
        "donorId": donor_id,
        "state": "DRAFT",
        "createdAt": created_at,
        "pickupAddress": donor.get("pickupAddress"),
        "pickupWindow": {"start": iso_utc(start), "end": iso_utc(end)},
        "photoKeys": [],
        "fieldSources": {},
        "ttl": expires,
        "gsi1pk": f"DONOR#{donor_id}",
        "gsi1sk": f"LST#DRAFT#{created_at}",
    }
    if donor.get("licensedCaterer"):
        meta["catererLicence"] = donor["licensedCaterer"]
    changes = [Create(key=listing_key(listing_id), item=meta)]
    if idempotency_key:
        changes.append(Create(key=idem_key, item={"listingId": listing_id, "ttl": expires}))
    try:
        uow.commit(
            changes=changes,
            audit=[
                AuditEntry.create(
                    listing_id=listing_id,
                    entity="LISTING",
                    entity_id=listing_id,
                    action="LISTING_CREATED",
                    actor=Actor(user_id=user_id, role=format_active_role(active)),
                    rules_version=None,
                    to_state="DRAFT",
                    now=now,
                )
            ],
        )
    except ConflictError:
        earlier = store.get(idem_key) if idempotency_key else None
        if not earlier:
            raise
        listing_id = earlier["listingId"]  # a parallel retry won the race
    return view(_load(store, listing_id, now))


# --- Edit ---


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _is_number(v: Any) -> bool:
    return isinstance(v, int | float) and not isinstance(v, bool)


def _time(v: Any) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(v) if isinstance(v, str) else None
    except ValueError:
        return None
    return parsed if parsed and parsed.tzinfo else None


def _check_dish(i: int, d: Any, rules: SafetyRules) -> list[Field]:
    at = f"dishes[{i}]"
    if not isinstance(d, Mapping):
        return [Field(at, "OUT_OF_RANGE")]
    errors = []
    name = d.get("name")
    if not isinstance(name, str) or len(name) > NAME_MAX:
        errors.append(Field(f"{at}.name", "OUT_OF_RANGE"))
    cats = d.get("foodCategories") or []
    if not isinstance(cats, list) or any(c not in rules.categories for c in cats):
        errors.append(Field(f"{at}.foodCategories", "UNKNOWN_VALUE"))
    if d.get("holdingState") not in (None, *rules.limits_minutes):
        errors.append(Field(f"{at}.holdingState", "UNKNOWN_VALUE"))
    if d.get("diet") not in (None, *DIETS):
        errors.append(Field(f"{at}.diet", "UNKNOWN_VALUE"))
    allergens = d.get("allergens") or []
    if not isinstance(allergens, list) or not all(isinstance(a, str) for a in allergens):
        errors.append(Field(f"{at}.allergens", "OUT_OF_RANGE"))
    if not isinstance(d.get("indivisible", False), bool):
        errors.append(Field(f"{at}.indivisible", "OUT_OF_RANGE"))
    plates = d.get("plates")
    if plates is not None and not (_is_int(plates) and 0 < plates <= MAX_PLATES):
        errors.append(Field(f"{at}.plates", "OUT_OF_RANGE"))
    return errors


def clean_dish(d: Mapping[str, Any], listing_id: str, known: set[str]) -> dict[str, Any]:
    dish_id = d.get("dishId") if d.get("dishId") in known else new_ulid()
    out: dict[str, Any] = {
        "dishId": dish_id,
        "listingId": listing_id,
        "name": d["name"].strip(),
        "foodCategories": list(d.get("foodCategories") or []),
        "allergens": list(d.get("allergens") or []),
        "indivisible": bool(d.get("indivisible", False)),
    }
    for k in ("holdingState", "diet", "plates"):
        if d.get(k) is not None:
            out[k] = d[k]
    return out


def _check_photos(
    keys: Any, listing_id: str, media: MediaStore, intake: IntakeRules
) -> list[Field]:
    if not isinstance(keys, list) or not all(isinstance(k, str) for k in keys):
        return [Field("photoKeys", "OUT_OF_RANGE")]
    if len(keys) > intake.max_photos:
        return [Field("photoKeys", "TOO_MANY_PHOTOS")]
    for i, key in enumerate(keys):
        if not key.startswith(f"photos/{listing_id}/"):
            return [Field(f"photoKeys[{i}]", "NOT_YOURS")]
        size = media.size(key)
        if size is None:
            return [Field(f"photoKeys[{i}]", "UPLOAD_MISSING")]
        if size > MAX_PHOTO_BYTES:
            return [Field(f"photoKeys[{i}]", "TOO_LARGE")]
    return []


def _check_field(name: str, v: Any, now: datetime, rules: SafetyRules) -> list[Field]:
    match name:
        case "plates":
            ok = v is None or (_is_int(v) and 0 < v <= MAX_PLATES)
        case "originalQuantity":
            ok = v is None or (
                isinstance(v, Mapping)
                and _is_number(v.get("value"))
                and v["value"] > 0
                and isinstance(v.get("unit"), str)
                and 0 < len(v["unit"]) <= 20
            )
        case "cookedAt":
            when = _time(v)
            if v is not None and when is None:
                return [Field(name, "OUT_OF_RANGE")]
            ok = when is None or when <= now + timedelta(minutes=5)
            if not ok:
                return [Field(name, "IN_FUTURE")]
        case "cookedAtUnknown" | "servedOrDisplayed":
            ok = v is None or isinstance(v, bool)
        case "holdingState":
            if v not in (None, *rules.limits_minutes):
                return [Field(name, "UNKNOWN_VALUE")]
            ok = True
        case "pickupWindow":
            start = _time(v.get("start")) if isinstance(v, Mapping) else None
            end = _time(v.get("end")) if isinstance(v, Mapping) else None
            ok = bool(start and end and start < end)
        case "pickupAddress":
            return address_errors(v)
        case "catererLicence":
            ok = v is None or (
                isinstance(v, Mapping)
                and all(isinstance(v.get(k, ""), str) for k in ("name", "fssaiNumber"))
            )
        case _:
            ok = True
    return [] if ok else [Field(name, "OUT_OF_RANGE")]


def edit_draft(
    accounts: AccountStore,
    store: ListingStore,
    media: MediaStore,
    *,
    user_id: str,
    membership: Membership,
    listing_id: str,
    patch: Mapping[str, Any],
    now: datetime,
    intake: IntakeRules,
    types: DonorTypes,
    rules: SafetyRules,
) -> dict[str, Any]:
    """Save hand edits (`source: DONOR`, D86); return the Listing, preview Verdict, problems."""
    record, donor, active = own_draft(
        accounts,
        store,
        listing_id,
        user_id=user_id,
        membership=membership,
        action="LISTING_CREATE",
        now=now,
    )
    if record.meta.get("state") != "DRAFT":
        # Lowering plates after confirm (D75) belongs to the Listing lifecycle ticket.
        raise ServiceError(409, "INVALID_TRANSITION", "Only a draft can be edited here")

    errors = [Field(k, "NOT_EDITABLE") for k in patch if k not in EDITABLE]
    for k, v in patch.items():
        if k == "dishes":
            if not isinstance(v, list) or len(v) > MAX_DISHES:
                errors.append(Field("dishes", "OUT_OF_RANGE"))
            else:
                errors += [e for i, d in enumerate(v) for e in _check_dish(i, d, rules)]
        elif k == "photoKeys":
            errors += _check_photos(v, listing_id, media, intake)
        elif k in EDITABLE:
            errors += _check_field(k, v, now, rules)
    if errors:
        raise _fail(errors)

    sets: dict[str, Any] = {}
    removes: list[str] = []
    for k, v in patch.items():
        if k == "dishes":
            continue
        if v is None:
            removes.append(k)
        else:
            sets[k] = v
    sources = {**(record.meta.get("fieldSources") or {}), **dict.fromkeys(patch, "DONOR")}
    sets["fieldSources"] = sources
    dishes = None
    if "dishes" in patch:
        known = {d["dishId"] for d in record.dishes}
        dishes = [clean_dish(d, listing_id, known) for d in patch["dishes"]]
    store.save_draft(record, set_fields=sets, remove=removes, dishes=dishes)
    return draft_review(store, listing_id, donor, active, now, intake, types, rules)


def draft_review(
    store: ListingStore,
    listing_id: str,
    donor: Mapping[str, Any],
    active: ActiveRole,
    now: datetime,
    intake: IntakeRules,
    types: DonorTypes,
    rules: SafetyRules,
) -> dict[str, Any]:
    """The review screen's data: Listing + preview Verdict (criterion 13) + problems."""
    record = _load(store, listing_id, now)
    # No Dish yet → nothing to assess; the form shows the gap instead (criterion 13).
    preview = (
        food_safety.preview_listing(store, listing_id, viewer=active, now=now, rules=rules)
        if record.dishes
        else None
    )
    return {
        "listing": view(record),
        "preview": preview,
        "problems": [p.to_dict() for p in problems(record, donor, intake, types)],
    }


# --- Read ---


def _resource(found: ListingView) -> Resource:
    return Resource(
        donor_id=found.donor_id,
        site_ids=frozenset(s.site_id for s in found.shares),
        org_ids=frozenset(
            {s.org_id for s in found.shares if s.org_id} | {j.org_id for j in found.jobs}
        ),
        volunteer_ids=frozenset(j.volunteer_id for j in found.jobs if j.volunteer_id),
    )


def authorize_view(
    access: Any, *, user_id: str, membership: Membership, listing_id: str
) -> ActiveRole:
    """Anyone on the Listing may view it (D27); others get 404/403."""
    found = access.listing(listing_id)
    if found is None:
        raise ServiceError(404, "NOT_FOUND", "Listing not found")
    return authorize(user_id, membership, "LISTING_VIEW", _resource(found))


def get_listing(
    accounts: AccountStore,
    store: ListingStore,
    access: Any,
    *,
    user_id: str,
    membership: Membership,
    listing_id: str,
    now: datetime,
    intake: IntakeRules,
    types: DonorTypes,
    rules: SafetyRules,
    shares: Callable[[str], list[dict[str, Any]]] | None = None,
) -> dict[str, Any]:
    """The Listing; a confirmed one shows its Shares to its Donor and Platform Admin."""
    active = authorize_view(access, user_id=user_id, membership=membership, listing_id=listing_id)
    record = _load(store, listing_id, now)
    owner = active.role == "DONOR"
    if owner and record.meta.get("state") == "DRAFT":
        donor = _donor(accounts, membership)
        return draft_review(store, listing_id, donor, active, now, intake, types, rules)
    # Full address only for the Donor and Platform Admin here; Jobs reveal it later (D27).
    full = owner or active.role == "PLATFORM_ADMIN"
    out: dict[str, Any] = {"listing": view(record, full_address=full)}
    if full and shares is not None:
        out["shares"] = shares(listing_id)
    return out


def get_label(
    accounts: AccountStore,
    store: ListingStore,
    access: Any,
    *,
    user_id: str,
    membership: Membership,
    listing_id: str,
) -> dict[str, Any]:
    """FSSAI Label for anyone on the Listing, with the Donor's business name (food-safety 06)."""
    authorize_view(access, user_id=user_id, membership=membership, listing_id=listing_id)
    record = store.load(listing_id)
    donor = accounts.donor(record.meta["donorId"]) if record else None
    return food_safety.get_label(store, listing_id, donor_name=(donor or {}).get("businessName"))


# --- Uploads ---


def create_upload(
    accounts: AccountStore,
    store: ListingStore,
    media: MediaStore,
    *,
    user_id: str,
    membership: Membership,
    body: Mapping[str, Any],
    now: datetime,
) -> dict[str, Any]:
    """Presigned PUT for one draft photo (5 min, one key). Audio arrives with voice intake."""
    if body.get("kind") != "PHOTO":
        raise _fail([Field("kind", "UNKNOWN_VALUE")])
    ext = PHOTO_TYPES.get(body.get("contentType", ""))
    if ext is None:
        raise _fail([Field("contentType", "UNKNOWN_VALUE")])
    listing_id = body.get("listingId")
    if not isinstance(listing_id, str) or not listing_id:
        raise _fail([Field("listingId", "REQUIRED")])
    record, _, _ = own_draft(
        accounts,
        store,
        listing_id,
        user_id=user_id,
        membership=membership,
        action="LISTING_CREATE",
        now=now,
    )
    if record.meta.get("state") != "DRAFT":
        raise ServiceError(409, "INVALID_TRANSITION", "Photos are added to drafts only")
    key = f"photos/{listing_id}/{new_ulid()}.{ext}"
    return {
        "key": key,
        "url": media.presign_put(key, body["contentType"]),
        "expiresAt": iso_utc(now + timedelta(seconds=UPLOAD_EXPIRES_S)),
    }


# --- Confirm ---


def confirm(
    accounts: AccountStore,
    store: ListingStore,
    uow: UnitOfWork,
    scheduler: Any,
    *,
    user_id: str,
    membership: Membership,
    listing_id: str,
    body: Mapping[str, Any],
    now: datetime,
    intake: IntakeRules,
    types: DonorTypes,
    rules: SafetyRules,
    current_terms: str,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    """Draft → Open via food safety confirm.

    Blocks on new terms not yet accepted (403, criterion 11) and on
    `validate_for_confirm` problems (422).
    """
    record, donor, active = own_draft(
        accounts,
        store,
        listing_id,
        user_id=user_id,
        membership=membership,
        action="LISTING_CONFIRM",
        now=now,
    )
    idem_key = {"pk": f"IDEM#{user_id}", "sk": f"CONFIRM#{listing_id}#{idempotency_key}"}
    if idempotency_key:
        earlier = store.get(idem_key)
        if earlier:  # a retry of a confirm that went through: same answer again
            return _confirmed_view(_load(store, listing_id, now))
    if terms_acceptance_needed(donor.get("termsVersion"), current=current_terms):
        raise ServiceError(403, "TERMS_UPDATE_REQUIRED", "Accept the new terms first")
    if record.meta.get("state") == "DRAFT":
        found = problems(record, donor, intake, types)
        if found:
            raise _fail(found, 422)
    result = food_safety.confirm_listing(
        uow,
        store,
        scheduler,
        listing_id,
        viewer=active,
        actor=Actor(user_id=user_id, role=format_active_role(active)),
        decision=body.get("decision"),
        reason=body.get("reason"),
        now=now,
        rules=rules,
        transcripts=[
            {k: t[k] for k in ("at", "question", "transcript") if t.get(k)}
            for t in (record.meta.get("intake") or {}).get("turns") or []
            if t.get("transcript") or t.get("question")
        ],
        extra_changes=(
            [
                Create(
                    key=idem_key,
                    item={"listingId": listing_id, "ttl": _epoch(now + timedelta(hours=24))},
                )
            ]
            if idempotency_key
            else []
        ),
    )
    return result.listing


_CONFIRM_FIELDS = (
    "listingId",
    "state",
    "verdict",
    "reasons",
    "safeUntil",
    "setBy",
    "expired",
    "assessedAt",
    "rulesVersion",
    "assessment",
    "fssaiLabel",
    "version",
)


def _confirmed_view(record: ListingRecord) -> dict[str, Any]:
    """The confirm response, rebuilt from the stored Listing (Idempotency-Key replay)."""
    return {k: record.meta[k] for k in _CONFIRM_FIELDS if k in record.meta}
