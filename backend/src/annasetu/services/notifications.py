"""Notifier and in-app inbox (notifications spec, D34, D84, D90, D105).

`notify` turns one domain event into notifications: it closes what the event
closes (pushing `notification.closed`), then stores one notification per
recipient (dedupe key, conditional put) and pushes `notification.new`. Action-
needed ones also go out by email and Web Push when the user allows it.
"""

import hashlib
import logging
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Protocol

from annasetu.adapters.notification_store import RETENTION_S, NotificationStore
from annasetu.domain.events import DomainEvent
from annasetu.domain.ids import new_ulid
from annasetu.domain.notifications import (
    EMAIL,
    PUSH,
    JobCtx,
    ListingContext,
    Recipient,
    ShareCtx,
    closes,
    recipients,
)
from annasetu.domain.permissions import Membership
from annasetu.domain.timefmt import epoch_ms, iso_utc
from annasetu.services.errors import ServiceError

log = logging.getLogger(__name__)

NEW, CLOSED = "notification.new", "notification.closed"


class ListingReader(Protocol):
    def get(self, key: Mapping[str, str]) -> dict[str, Any] | None: ...
    def shares(self, listing_id: str) -> list[dict[str, Any]]: ...
    def jobs(self, listing_id: str) -> list[dict[str, Any]]: ...


class Channel(Protocol):
    """Email or Web Push delivery for one action-needed notification."""

    def deliver(self, user: Mapping[str, Any], notification: Mapping[str, Any]) -> bool: ...


@dataclass
class NotifierPorts:
    store: NotificationStore
    listings: ListingReader
    push_ws: Callable[[str, Mapping[str, Any]], Any]
    users: Callable[[str], Mapping[str, Any] | None] = lambda _u: None
    channels: Mapping[str, Channel] = field(default_factory=dict)


@dataclass
class NotifyResult:
    created: int = 0
    duplicates: int = 0
    closed: int = 0
    sent: dict[str, int] = field(default_factory=dict)


# --- Context ---------------------------------------------------------------------------


def listing_context(ports: NotifierPorts, event: DomainEvent) -> ListingContext:
    lid, d = event.listing_id, event.data
    meta = ports.listings.get({"pk": f"LST#{lid}", "sk": "META"}) if lid else None
    raw_shares = ports.listings.shares(lid) if lid else []
    raw_jobs = ports.listings.jobs(lid) if lid else []
    shares = {
        s["shareId"]: ShareCtx(
            site_id=s["siteId"],
            org_id=s["orgId"],
            state=s["state"],
            plates_unclaimed=int(s.get("platesUnclaimed") or 0),
        )
        for s in raw_shares
    }
    jobs = {
        j["jobId"]: JobCtx(share_id=j["shareId"], volunteer_id=j["volunteerId"], state=j["state"])
        for j in raw_jobs
    }
    sites = {s.site_id for s in shares.values()} | ({d["siteId"]} if d.get("siteId") else set())
    orgs = {s.org_id for s in shares.values()} | ({d["orgId"]} if d.get("orgId") else set())
    donor_id = (meta or {}).get("donorId") or d.get("donorId")
    store = ports.store
    return ListingContext(
        listing_id=lid,
        donor_id=donor_id,
        donor_users=tuple(store.members("DONOR", donor_id)) if donor_id else (),
        shares=shares,
        jobs=jobs,
        site_incharges={s: tuple(store.members("SITE_INCHARGE", s)) for s in sorted(sites)},
        org_admins={o: tuple(store.members("ORG_ADMIN", o)) for o in sorted(orgs)},
        platform_admins=(
            tuple(store.members("PLATFORM_ADMIN")) if d.get("notifyPlatformAdmin") else ()
        ),
    )


# --- Notifier ----------------------------------------------------------------------------


def view(item: Mapping[str, Any]) -> dict[str, Any]:
    """What the inbox and WebSocket show: no keys, no dedupe internals."""
    keys = (
        "notificationId",
        "type",
        "at",
        "role",
        "scopeId",
        "listingId",
        "entityId",
        "params",
        "actionNeeded",
        "deepLink",
        "readAt",
        "closedAt",
        "closedByRole",
    )
    return {k: item[k] for k in keys if item.get(k) is not None}


def _item(r: Recipient, event: DomainEvent, now: datetime) -> dict[str, Any]:
    nid = new_ulid(now_ms=epoch_ms(now))
    item: dict[str, Any] = {
        "pk": f"USER#{r.user_id}",
        "sk": f"NOTIF#{nid}",
        "notificationId": nid,
        "userId": r.user_id,
        "role": r.role,
        "scopeId": r.scope_id,
        "type": r.type,
        "at": iso_utc(now),
        "listingId": event.listing_id,
        "entityId": event.entity_id,
        "eventId": event.event_id,
        "params": dict(r.params),
        "actionNeeded": r.action_needed,
        "deepLink": r.deep_link,
        "dedupeKey": r.dedupe_key,
        "closesOn": list(r.closes_on) or None,
        "closeKey": r.close_key,
        "channelsSent": {"inApp": True, EMAIL: False, PUSH: False},
        "ttl": int(now.timestamp()) + RETENTION_S,
    }
    if r.close_key:
        item["gsi8pk"] = f"CLOSE#{r.close_key}"
        item["gsi8sk"] = f"{r.type}#{r.user_id}"
    return item


def _ws(ports: NotifierPorts, user_id: str, type_: str, data: Mapping[str, Any], now: datetime):
    try:
        ports.push_ws(user_id, {"type": type_, "at": iso_utc(now), "data": dict(data)})
    except Exception:
        # Live push is best effort: the inbox polls every 5 s when the socket is down.
        log.exception("WebSocket push failed", extra={"userId": user_id})


def _send_channels(
    ports: NotifierPorts, item: dict[str, Any], result: NotifyResult
) -> dict[str, bool]:
    sent = {"inApp": True, EMAIL: False, PUSH: False}
    if not item["actionNeeded"] or not ports.channels:
        return sent
    user = ports.users(item["userId"]) or {}
    prefs = user.get("notificationPrefs") or {}
    for name, channel in ports.channels.items():
        if prefs.get(name, True) is False:
            continue
        try:
            sent[name] = bool(channel.deliver(user, item))
        except Exception:
            log.exception("Channel failed", extra={"channel": name, "userId": item["userId"]})
            continue
        if sent[name]:
            result.sent[name] = result.sent.get(name, 0) + 1
    return sent


def notify(ports: NotifierPorts, event: DomainEvent, *, now: datetime) -> NotifyResult:
    result = NotifyResult()
    at = iso_utc(now)
    for close_key, types in closes(event):
        for n in ports.store.open_to_close(close_key, types):
            if ports.store.close(n["userId"], n["notificationId"], at=at, by_role=event.actor.role):
                result.closed += 1
                data = {"notificationId": n["notificationId"], "closedAt": at}
                _ws(ports, n["userId"], CLOSED, {**data, "closedByRole": event.actor.role}, now)
    rs = recipients(event, listing_context(ports, event))
    for r in rs:
        item = _item(r, event, now)
        if not ports.store.put_once(item):
            result.duplicates += 1
            continue
        result.created += 1
        _ws(ports, r.user_id, NEW, view(item), now)
        sent = _send_channels(ports, item, result)
        if sent[EMAIL] or sent[PUSH]:
            ports.store.set_channels(r.user_id, item["notificationId"], sent)
    return result


# --- Inbox -------------------------------------------------------------------------------


def inbox(
    store: NotificationStore,
    *,
    user_id: str,
    membership: Membership,
    unread: bool,
    action_needed: bool,
    now: datetime,
) -> dict[str, Any]:
    rows = store.inbox(
        user_id,
        role=membership.role,
        scope_id=membership.scope_id,
        unread=unread,
        action_needed=action_needed,
        now_epoch=int(now.timestamp()),
    )
    items = [view(r) for r in rows]
    return {"items": items, "unread": sum(1 for i in items if not i.get("readAt"))}


def mark_read(
    store: NotificationStore, *, user_id: str, notification_id: str, now: datetime
) -> dict[str, Any]:
    found = store.notification(user_id, notification_id)
    if not found:  # someone else's id looks the same as a missing one
        raise ServiceError(404, "NOT_FOUND", "No such notification")
    store.mark_read(user_id, notification_id, at=iso_utc(now))
    return {**view(found), "readAt": found.get("readAt") or iso_utc(now)}


def read_all(
    store: NotificationStore, *, user_id: str, membership: Membership, now: datetime
) -> dict[str, int]:
    rows = store.inbox(
        user_id,
        role=membership.role,
        scope_id=membership.scope_id,
        unread=True,
        now_epoch=int(now.timestamp()),
    )
    for r in rows:
        store.mark_read(user_id, r["notificationId"], at=iso_utc(now))
    return {"read": len(rows)}


# --- Push subscriptions (D90) ----------------------------------------------------------


def _subscription_id(endpoint: str) -> str:
    """Same device, same id: re-subscribing replaces instead of duplicating."""
    return hashlib.sha256(endpoint.encode()).hexdigest()[:32]


def register_push(
    store: NotificationStore,
    *,
    user_id: str,
    body: Mapping[str, Any],
    user_agent: str | None,
    now: datetime,
) -> dict[str, Any]:
    endpoint = body.get("endpoint")
    keys = body.get("keys") if isinstance(body.get("keys"), dict) else {}
    errors = {}
    if not isinstance(endpoint, str) or not endpoint.startswith("https://") or len(endpoint) > 2048:
        errors["endpoint"] = "Must be the browser's https push endpoint"
    for k in ("p256dh", "auth"):
        if not isinstance(keys.get(k), str) or not keys[k] or len(keys[k]) > 256:
            errors[f"keys.{k}"] = "Required"
    if errors:
        raise ServiceError(400, "VALIDATION_FAILED", "Invalid push subscription", errors)
    sid = _subscription_id(str(endpoint))
    store.save_push(
        {
            "userId": user_id,
            "subscriptionId": sid,
            "endpoint": endpoint,
            "keys": {"p256dh": keys["p256dh"], "auth": keys["auth"]},
            "userAgent": (user_agent or "")[:256] or None,
            "createdAt": iso_utc(now),
        }
    )
    return {"subscriptionId": sid}


def delete_push(store: NotificationStore, *, user_id: str, subscription_id: str) -> None:
    """Own subscriptions only; deleting one that is gone is fine (sign-out retries)."""
    store.delete_push(user_id, subscription_id)
