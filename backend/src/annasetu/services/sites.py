"""Site operations: Site home, Headcount, "Pause Offers", Site settings (site-ops 02; D92).

Every change goes through the unit of work with its Audit entry and a domain event
(`HeadcountSet`, `SitePaused`, `SiteResumed`, `SiteSettingsChanged`). An Org Admin acting
for one of their Sites is recorded "on behalf of Site" (criterion 9).
"""

import hashlib
import logging
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

from annasetu.adapters.job_scheduler import JobScheduler
from annasetu.adapters.matching_store import MatchingStore
from annasetu.adapters.unit_of_work import ConflictError, Create, UnitOfWork, Update
from annasetu.domain.audit import SYSTEM_ACTOR, Actor, AuditEntry
from annasetu.domain.events import DomainEvent
from annasetu.domain.ids import new_ulid
from annasetu.domain.matching import MatchRules
from annasetu.domain.meal_service import (
    IST,
    MealServiceError,
    is_paused,
    meal_service_at,
    need,
    parse_meal_services,
    pause_until,
    service_day,
    validate_meal_services,
)
from annasetu.domain.permissions import Membership, Resource, site_fields_denied
from annasetu.domain.timefmt import iso_utc
from annasetu.services.accounts import authorize
from annasetu.services.errors import ServiceError, validation_failed

log = logging.getLogger(__name__)

HEADCOUNT_MAX = 5000
STORAGE_MAX = 5000
REASON_MAX = 500
NAME_MAX = 40
ADDRESS_MAX = 300
DIETS = ("VEG", "NON_VEG", "JAIN")
# Headcount may be set for yesterday (late entry) up to a week ahead.
HEADCOUNT_DAYS_BACK, HEADCOUNT_DAYS_AHEAD = 1, 7
SETTINGS_FIELDS = (
    "storagePlates",
    "mealServices",
    "diets",
    "canReheat",
    "sensitive",
    "exactAddress",
    "location",
)
# Never copied into the Audit snapshot: exact places of vulnerable people (D27).
_PRIVATE_FIELDS = ("exactAddress", "location")


@dataclass(frozen=True)
class SitesPorts:
    uow: UnitOfWork
    store: MatchingStore
    rules: MatchRules


def site_key(site: Mapping[str, Any]) -> dict[str, str]:
    return {"pk": f"ORG#{site['orgId']}", "sk": f"SITE#{site['siteId']}"}


def headcount_key(site_id: str, day: date | str, meal_service_id: str) -> dict[str, str]:
    return {"pk": f"SITE#{site_id}", "sk": f"HC#{day}#{meal_service_id}"}


def load_site(store: MatchingStore, site_id: str) -> dict[str, Any]:
    site = store.entity(site_id)
    if site is None or not str(site.get("sk", "")).startswith("SITE#"):
        raise ServiceError(404, "NOT_FOUND", "Site not found")
    return site


def site_resource(site: Mapping[str, Any]) -> Resource:
    return Resource(site_ids={site["siteId"]}, org_ids={site["orgId"]})


def active_pause(site: Mapping[str, Any], now: datetime) -> datetime | None:
    raw = site.get("offersPausedUntil")
    until = datetime.fromisoformat(raw) if raw else None
    return until if is_paused(until, now) else None


def load_headcounts(store: MatchingStore, site_id: str, since: date) -> dict[tuple[str, str], dict]:
    out = {}
    for h in store.headcounts(site_id, since.isoformat()):
        _, day, ms_id = h["sk"].split("#", 2)
        out[(day, ms_id)] = h
    return out


def meal_service_rows(
    site: Mapping[str, Any],
    headcounts: Mapping[tuple[str, str], Mapping[str, Any]],
    *,
    now: datetime,
    rules: MatchRules,
) -> list[dict[str, Any]]:
    """Today's Meal Services (of the current Meal Service day) with Headcount and Need."""
    services = parse_meal_services(site.get("mealServices"))
    day = service_day(services, now)
    current = meal_service_at(services, now)
    yesterday = (day - timedelta(days=1)).isoformat()
    rows = []
    for ms in sorted(services, key=lambda m: m.start):
        record = headcounts.get((day.isoformat(), ms.meal_service_id)) or {}
        raw = record.get("headcount")
        headcount = None if raw is None else int(raw)
        received = int(record.get("platesReceived") or 0)
        n = need(
            headcount=headcount,
            plates_received=received,
            capacity=int(site.get("capacity") or 0),
            estimate_fraction=rules.estimated_need_factor,
        )
        before = (headcounts.get((yesterday, ms.meal_service_id)) or {}).get("headcount")
        is_current = current is not None and current.meal_service == ms and current.date == day
        rows.append(
            {
                "mealServiceId": ms.meal_service_id,
                "name": ms.name,
                "start": ms.start.strftime("%H:%M"),
                "end": ms.end.strftime("%H:%M"),
                "date": day.isoformat(),
                "headcount": headcount,
                "platesReceived": received,
                "need": n.need,
                "estimated": n.estimated,
                "current": is_current,
                "inProgress": bool(is_current and current and current.in_progress),
                "yesterdayHeadcount": None if before is None else int(before),
            }
        )
    return rows


def site_view(
    site: Mapping[str, Any],
    headcounts: Mapping[tuple[str, str], Mapping[str, Any]],
    *,
    now: datetime,
    rules: MatchRules,
    pending_offers: int,
) -> dict[str, Any]:
    """`GET /sites/{id}`: own Site, so the exact address is included (D27)."""
    keys = ("siteId", "orgId", "name", "area", "city", "location", "exactAddress", "purpose")
    out: dict[str, Any] = {k: site[k] for k in keys if site.get(k) is not None}
    until = active_pause(site, now)
    out.update(
        sensitive=bool(site.get("sensitive")),
        capacity=int(site.get("capacity") or 0),
        diets=list(site.get("diets") or []),
        canReheat=bool(site.get("canReheat")),
        storagePlates=int(site.get("storagePlates") or 0),
        mealServices=list(site.get("mealServices") or []),
        paused=until is not None,
        offersPausedUntil=iso_utc(until) if until else None,
        pauseReason=site.get("pauseReason") if until else None,
        today=meal_service_rows(site, headcounts, now=now, rules=rules),
        pendingOffers=pending_offers,
        version=int(site.get("version") or 1),
    )
    return out


def _view(ports: SitesPorts, site_id: str, now: datetime) -> dict[str, Any]:
    site = load_site(ports.store, site_id)
    day = service_day(parse_meal_services(site.get("mealServices")), now)
    return site_view(
        site,
        load_headcounts(ports.store, site_id, day - timedelta(days=1)),
        now=now,
        rules=ports.rules,
        pending_offers=len(ports.store.site_shares(site_id, "OFFERED")),
    )


def get_site(
    ports: SitesPorts, site_id: str, *, user_id: str, membership: Membership, now: datetime
) -> dict[str, Any]:
    authorize(user_id, membership, "SITE_VIEW", site_resource(load_site(ports.store, site_id)))
    return _view(ports, site_id, now)


def _on_behalf(membership: Membership, site_id: str) -> dict[str, Any]:
    """Org Admin acting for a Site (criterion 9, D92)."""
    return {"onBehalfOfSite": site_id} if membership.role == "ORG_ADMIN" else {}


def _event(type_: str, site: Mapping[str, Any], actor: Actor, now: datetime, **data: Any):
    return DomainEvent.create(
        type=type_,
        listing_id=None,
        entity_id=site["siteId"],
        actor=actor,
        data={"siteId": site["siteId"], "orgId": site["orgId"], **data},
        now=now,
    )


def _audit(action: str, site: Mapping[str, Any], actor: Actor, now: datetime, **fields: Any):
    return AuditEntry.create(
        listing_id=None, entity="SITE", entity_id=site["siteId"], action=action, actor=actor,
        rules_version=None, now=now, **fields,
    )  # fmt: skip


def _commit(ports: SitesPorts, **kwargs: Any) -> None:
    try:
        ports.uow.commit(**kwargs)
    except ConflictError:
        raise ServiceError(409, "VERSION_CONFLICT", "Changed meanwhile; refresh") from None


def _int_field(value: Any, field: str, top: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise validation_failed([{"field": field, "code": "NOT_A_NUMBER"}])
    if not 0 <= value <= top:
        raise validation_failed([{"field": field, "code": "OUT_OF_RANGE"}])
    return value


def set_headcount(
    ports: SitesPorts,
    site_id: str,
    day: str,
    meal_service_id: str,
    *,
    user_id: str,
    membership: Membership,
    actor: Actor,
    body: Mapping[str, Any],
    now: datetime,
) -> dict[str, Any]:
    """`PUT /sites/{id}/headcount/{date}/{mealServiceId} {headcount}` (D92; criterion 9)."""
    site = load_site(ports.store, site_id)
    org_status = ports.store.org_statuses([site["orgId"]]).get(site["orgId"])
    authorize(user_id, membership, "HEADCOUNT_UPDATE", site_resource(site), org_status=org_status)
    headcount = _int_field(body.get("headcount"), "headcount", HEADCOUNT_MAX)
    try:
        when = date.fromisoformat(day)
    except ValueError:
        raise validation_failed([{"field": "date", "code": "INVALID_DATE"}]) from None
    today = now.astimezone(IST).date()
    if not -HEADCOUNT_DAYS_BACK <= (when - today).days <= HEADCOUNT_DAYS_AHEAD:
        raise validation_failed([{"field": "date", "code": "OUT_OF_RANGE"}])
    ids = {m.meal_service_id for m in parse_meal_services(site.get("mealServices"))}
    if meal_service_id not in ids:
        raise ServiceError(404, "NOT_FOUND", "No such Meal Service")
    key = headcount_key(site_id, when, meal_service_id)
    existing = ports.store.get(key)
    fields = {"headcount": headcount, "estimated": False, "updatedAt": iso_utc(now)}
    if existing is None:
        change: Create | Update = Create(
            key=key,
            item={
                **key,
                "siteId": site_id,
                "date": when.isoformat(),
                "mealServiceId": meal_service_id,
                "platesReceived": 0,
                **fields,
            },
        )
        before = None
    else:
        change = Update(key=key, expected_version=int(existing["version"]), set=fields)
        before = existing.get("headcount")
    detail = {"date": when.isoformat(), "mealServiceId": meal_service_id}
    behalf = _on_behalf(membership, site_id)
    _commit(
        ports,
        changes=[change],
        audit=[
            _audit(
                "HEADCOUNT_SET",
                site,
                actor,
                now,
                from_state=None if before is None else str(before),
                to_state=str(headcount),
                snapshot=detail,
                evidence=behalf or None,
            )
        ],
        events=[_event("HeadcountSet", site, actor, now, headcount=headcount, **detail, **behalf)],
    )
    return _view(ports, site_id, now)


def set_pause(
    ports: SitesPorts,
    site_id: str,
    *,
    user_id: str,
    membership: Membership,
    actor: Actor,
    body: Mapping[str, Any],
    now: datetime,
) -> dict[str, Any]:
    """`POST /sites/{id}/pause {paused, reason?}`: until the next Meal Service day (D92, D101)."""
    site = load_site(ports.store, site_id)
    authorize(user_id, membership, "SITE_PAUSE", site_resource(site))
    paused = body.get("paused")
    raw_reason = body.get("reason")
    reason = raw_reason.strip() if isinstance(raw_reason, str) else ""
    errors = []
    if not isinstance(paused, bool):
        errors.append({"field": "paused", "code": "REQUIRED"})
    if len(reason) > REASON_MAX:
        errors.append({"field": "reason", "code": "OUT_OF_RANGE"})
    if errors:
        raise validation_failed(errors)
    behalf = _on_behalf(membership, site_id)
    key, version = site_key(site), int(site["version"])
    if paused:
        until = pause_until(parse_meal_services(site.get("mealServices")), now)
        set_fields: dict[str, Any] = {"offersPausedUntil": iso_utc(until)}
        if reason:
            set_fields["pauseReason"] = reason
        change = Update(
            key=key,
            expected_version=version,
            set=set_fields,
            remove=[] if reason else ["pauseReason"],
        )
        action, to_state, event = "SITE_PAUSED", "PAUSED", "SitePaused"
        data: dict[str, Any] = {"until": iso_utc(until)}
    else:
        if active_pause(site, now) is None:
            return _view(ports, site_id, now)  # nothing to resume
        change = Update(
            key=key, expected_version=version, remove=["offersPausedUntil", "pauseReason"]
        )
        action, to_state, event, data = "SITE_RESUMED", "ACTIVE", "SiteResumed", {}
    _commit(
        ports,
        changes=[change],
        audit=[
            _audit(
                action,
                site,
                actor,
                now,
                to_state=to_state,
                reason=reason or None,
                evidence=behalf or None,
            )
        ],
        events=[_event(event, site, actor, now, **data, **behalf)],
    )
    return _view(ports, site_id, now)


def _clean_meal_services(value: Any) -> list[dict[str, str]]:
    if not isinstance(value, list) or not value:
        raise validation_failed([{"field": "mealServices", "code": "REQUIRED"}])
    rows = []
    for i, m in enumerate(value):
        name = (
            m.get("name").strip() if isinstance(m, dict) and isinstance(m.get("name"), str) else ""
        )
        if not name or len(name) > NAME_MAX:
            raise validation_failed([{"field": f"mealServices[{i}].name", "code": "REQUIRED"}])
        ms_id = m.get("mealServiceId") or f"ms-{new_ulid().lower()}"
        rows.append(
            {
                "mealServiceId": str(ms_id),
                "name": name,
                "start": m.get("start"),
                "end": m.get("end"),
            }
        )
    try:
        services = parse_meal_services(rows)
        validate_meal_services(services)
    except (KeyError, TypeError, ValueError) as e:
        code = "MEAL_SERVICES_INVALID"
        if isinstance(e, MealServiceError) and "overlap" in str(e):
            code = "MEAL_SERVICES_OVERLAP"
        raise validation_failed([{"field": "mealServices", "code": code}]) from None
    for row, ms in zip(rows, services, strict=True):  # normalise to HH:MM
        row["start"], row["end"] = ms.start.strftime("%H:%M"), ms.end.strftime("%H:%M")
    return rows


def _clean_settings(body: Mapping[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for f, v in body.items():
        if f == "storagePlates":
            out[f] = _int_field(v, f, STORAGE_MAX)
        elif f == "mealServices":
            out[f] = _clean_meal_services(v)
        elif f == "diets":
            if not isinstance(v, list) or not v or any(d not in DIETS for d in v):
                raise validation_failed([{"field": f, "code": "UNKNOWN_VALUE"}])
            out[f] = sorted(set(v), key=DIETS.index)
        elif f in ("canReheat", "sensitive"):
            if not isinstance(v, bool):
                raise validation_failed([{"field": f, "code": "REQUIRED"}])
            out[f] = v
        elif f == "exactAddress":
            text = v.strip() if isinstance(v, str) else ""
            if not text or len(text) > ADDRESS_MAX:
                raise validation_failed([{"field": f, "code": "REQUIRED"}])
            out[f] = text
        elif f == "location":
            try:
                lat, lng = float(v["lat"]), float(v["lng"])
            except (KeyError, TypeError, ValueError):
                raise validation_failed([{"field": f, "code": "REQUIRED"}]) from None
            if not (6 <= lat <= 37 and 68 <= lng <= 98):  # India (data stays in India)
                raise validation_failed([{"field": f, "code": "OUT_OF_RANGE"}])
            out[f] = {"lat": lat, "lng": lng}
    return out


def update_settings(
    ports: SitesPorts,
    site_id: str,
    *,
    user_id: str,
    membership: Membership,
    actor: Actor,
    body: Mapping[str, Any],
    now: datetime,
) -> dict[str, Any]:
    """`PATCH /sites/{id}`: fields per role (criteria 8, 10)."""
    site = load_site(ports.store, site_id)
    authorize(user_id, membership, "SITE_SETTINGS_EDIT", site_resource(site))
    unknown = sorted(f for f in body if f not in SETTINGS_FIELDS)
    if unknown or not body:
        fields = [{"field": f, "code": "UNKNOWN_FIELD"} for f in unknown]
        raise validation_failed(fields or [{"field": "body", "code": "REQUIRED"}])
    denied = site_fields_denied(membership.role, body)
    if denied:
        raise ServiceError(
            403, "FIELD_NOT_ALLOWED", "Only the Org Admin can change this", {"fields": denied}
        )
    changes = {f: v for f, v in _clean_settings(body).items() if site.get(f) != v}
    if not changes:
        return _view(ports, site_id, now)
    changed = sorted(changes)
    public = [f for f in changed if f not in _PRIVATE_FIELDS]
    _commit(
        ports,
        changes=[Update(key=site_key(site), expected_version=int(site["version"]), set=changes)],
        audit=[
            _audit(
                "SITE_SETTINGS_CHANGED",
                site,
                actor,
                now,
                snapshot={
                    "fields": changed,
                    "before": {f: site.get(f) for f in public},
                    "after": {f: changes[f] for f in public},
                },
                evidence=_on_behalf(membership, site_id) or None,
            )
        ],
        events=[_event("SiteSettingsChanged", site, actor, now, fields=changed)],
    )
    return _view(ports, site_id, now)


# --- Delivery counter (site-ops 03; D92, criteria 1, 2, 11) ---------------------------

COUNT_RETRIES = 3


def count_delivery(
    ports: SitesPorts, data: Mapping[str, Any], job_id: str, *, now: datetime
) -> str:
    """On `JobDelivered`: add the actual Plates to the Headcount record of the Meal Service
    the Delivery counts for (in progress at confirmation, else next; set by jobs-tracking).
    No Headcount yet → the record is created flagged estimated. Each Job counts once."""
    site_id, ms_id, day = data.get("siteId"), data.get("mealServiceId"), data.get("mealServiceDate")
    plates = int(data.get("plates") or 0)
    if not (site_id and ms_id and day) or plates <= 0:
        return "SKIPPED"  # Site without Meal Services, or nothing delivered
    site = load_site(ports.store, str(site_id))
    key = headcount_key(site["siteId"], day, ms_id)
    for _ in range(COUNT_RETRIES):
        existing = ports.store.get(key)
        counted = list((existing or {}).get("countedJobs") or [])
        if job_id in counted:
            return "DUPLICATE"
        received = int((existing or {}).get("platesReceived") or 0) + plates
        fields = {"platesReceived": received, "countedJobs": [*counted, job_id]}
        if existing is None:
            change: Create | Update = Create(
                key=key,
                item={**key, "siteId": site["siteId"], "date": day, "mealServiceId": ms_id,
                      "estimated": True, **fields},
            )  # fmt: skip
        else:
            change = Update(key=key, expected_version=int(existing["version"]), set=fields)
        try:
            ports.uow.commit(
                changes=[change],
                audit=[
                    _audit(
                        "PLATES_RECEIVED_COUNTED",
                        site,
                        SYSTEM_ACTOR,
                        now,
                        to_state=str(received),
                        snapshot={
                            "date": day,
                            "mealServiceId": ms_id,
                            "jobId": job_id,
                            "plates": plates,
                        },
                    )  # fmt: skip
                ],
            )
        except ConflictError:
            continue  # another Delivery or a Headcount change won; read again
        return "COUNTED"
    raise ConflictError("Plates received kept changing")


# --- Headcount reminders (site-ops 04; D90, D92, criterion 7) -------------------------

PLAN_REMINDERS = "PLAN_HEADCOUNT_REMINDERS"
HEADCOUNT_REMINDER = "HEADCOUNT_REMINDER"


def reminder_name(site_id: str, day: str, meal_service_id: str) -> str:
    """Scheduler names allow 64 chars: hash the Site / date / Meal Service."""
    digest = hashlib.sha1(f"{site_id}#{day}#{meal_service_id}".encode()).hexdigest()  # noqa: S324
    return f"hc-{digest}"


def plan_headcount_reminders(ports: SitesPorts, timers: JobScheduler, *, now: datetime) -> int:
    """Daily: one timer per Meal Service starting today (IST), lead time before its start.
    Times already past are skipped. Returns timers scheduled."""
    day = now.astimezone(IST).date()
    planned = 0
    for site in ports.store.sites(ports.rules.default_city):
        if site.get("active", True) is False:
            continue
        for ms in parse_meal_services(site.get("mealServices")):
            at = datetime.combine(day, ms.start, IST) - ports.rules.headcount_reminder_lead
            if at <= now:
                continue
            payload = {
                "kind": HEADCOUNT_REMINDER,
                "siteId": site["siteId"],
                "date": day.isoformat(),
                "mealServiceId": ms.meal_service_id,
            }
            try:
                timers.schedule(
                    reminder_name(site["siteId"], day.isoformat(), ms.meal_service_id), at, payload
                )
            except Exception:
                log.exception("Headcount reminder not scheduled", extra={"siteId": site["siteId"]})
                continue
            planned += 1
    return planned


def headcount_reminder(
    ports: SitesPorts, site_id: str, day: str, meal_service_id: str, *, now: datetime
) -> str:
    """Timer fired: remind the Site In-charge (in-app, D90) only if Headcount is still missing.
    A marker item makes it one reminder per Meal Service per day."""
    try:
        site = load_site(ports.store, site_id)
    except ServiceError:
        return "SKIPPED"
    services = {m.meal_service_id: m for m in parse_meal_services(site.get("mealServices"))}
    ms = services.get(meal_service_id)
    if ms is None:
        return "SKIPPED"  # Meal Service removed meanwhile
    record = ports.store.get(headcount_key(site_id, day, meal_service_id)) or {}
    if record.get("headcount") is not None:
        return "SET"
    starts_at = datetime.combine(date.fromisoformat(day), ms.start, IST)
    marker = {"pk": f"SITE#{site_id}", "sk": f"HCREMIND#{day}#{meal_service_id}"}
    detail = {"date": day, "mealServiceId": meal_service_id}
    try:
        ports.uow.commit(
            changes=[Create(key=marker, item={**marker, "sentAt": iso_utc(now)})],
            audit=[_audit("HEADCOUNT_REMINDER_SENT", site, SYSTEM_ACTOR, now, snapshot=detail)],
            events=[
                _event(
                    "HeadcountMissing",
                    site,
                    SYSTEM_ACTOR,
                    now,
                    **detail,
                    mealServiceName=ms.name,
                    startsAt=iso_utc(starts_at),
                )
            ],
        )
    except ConflictError:
        return "DUPLICATE"
    return "REMINDED"


def handle_site_timer(
    ports: SitesPorts, timers: JobScheduler, payload: Mapping[str, Any], *, now: datetime
) -> str:
    kind = payload.get("kind")
    if kind == PLAN_REMINDERS:
        return f"PLANNED {plan_headcount_reminders(ports, timers, now=now)}"
    if kind == HEADCOUNT_REMINDER:
        return headcount_reminder(
            ports,
            str(payload["siteId"]),
            str(payload["date"]),
            str(payload["mealServiceId"]),
            now=now,
        )
    return "UNKNOWN"
