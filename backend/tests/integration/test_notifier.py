"""Notifier + inbox (notifications 02: criteria 1, 2, 3, 10, 14 server side; D34, D105)."""

import json
from datetime import UTC, datetime, timedelta

import pytest

from annasetu.adapters.dynamo_codec import to_item
from annasetu.adapters.job_store import JobStore
from annasetu.adapters.notification_store import NotificationStore, member_index
from annasetu.domain.audit import Actor
from annasetu.domain.events import DomainEvent
from annasetu.domain.permissions import Membership
from annasetu.handlers.events import notifier as notifier_handler
from annasetu.services import notifications as svc
from annasetu.services.errors import ServiceError

NOW = datetime(2026, 12, 19, 12, 0, tzinfo=UTC)
SENSITIVE_ADDRESS = "House 12, Lane 4, Secret Nagar"


class FakeChannel:
    def __init__(self, fail=False):
        self.sent, self.fail = [], fail

    def deliver(self, user, notification):
        if self.fail:
            raise RuntimeError("down")
        self.sent.append((user.get("userId"), notification["type"]))
        return True


class World:
    def __init__(self, ddb, table):
        self.ddb, self.table = ddb, table
        self.store = NotificationStore(ddb, core_table=table)
        self.ws: list[tuple[str, dict]] = []
        self.users: dict[str, dict] = {}
        self.email, self.push = FakeChannel(), FakeChannel()

    def put(self, item):
        self.ddb.put_item(TableName=self.table, Item=to_item(item))

    def member(self, user_id, role, scope=None, status="ACTIVE"):
        sk = f"ROLE#{role}#{scope}" if scope else f"ROLE#{role}"
        self.put(
            {
                "pk": f"USER#{user_id}",
                "sk": sk,
                "status": status,
                **member_index(role, scope, user_id),
            }
        )
        self.users.setdefault(
            user_id, {"userId": user_id, "notificationPrefs": {"email": True, "push": True}}
        )

    def ports(self, channels=True):
        return svc.NotifierPorts(
            store=self.store,
            listings=JobStore(self.ddb, core_table=self.table),
            push_ws=lambda u, m: self.ws.append((u, m)),
            users=self.users.get,
            channels={"email": self.email, "push": self.push} if channels else {},
        )

    def inbox(self, user_id, role, scope=None, **kw):
        m = Membership(role=role, scope_id=scope, status="ACTIVE")
        return svc.inbox(
            self.store,
            user_id=user_id,
            membership=m,
            unread=kw.get("unread", False),
            action_needed=kw.get("action_needed", False),
            now=NOW,
        )


@pytest.fixture
def w(ddb, core_table):
    world = World(ddb, core_table)
    world.put({"pk": "LST#L1", "sk": "META", "listingId": "L1", "donorId": "D1"})
    world.put(
        {
            "pk": "ORG#O1",
            "sk": "SITE#S1",
            "siteId": "S1",
            "address": SENSITIVE_ADDRESS,
            "sensitive": True,
        }
    )
    world.put(
        {
            "pk": "LST#L1",
            "sk": "SHARE#SH1",
            "shareId": "SH1",
            "listingId": "L1",
            "siteId": "S1",
            "orgId": "O1",
            "state": "OFFERED",
            "platesUnclaimed": 0,
        }
    )
    world.member("donor", "DONOR", "D1")
    world.member("si", "SITE_INCHARGE", "S1")
    world.member("si-other", "SITE_INCHARGE", "S2")
    world.member("si-left", "SITE_INCHARGE", "S1", status="REMOVED")
    world.member("oa", "ORG_ADMIN", "O1")
    world.member("pa", "PLATFORM_ADMIN")
    return world


def event(type_, entity_id, data=None, event_id="E1", actor=None):
    return DomainEvent.create(
        type=type_,
        listing_id="L1",
        entity_id=entity_id,
        actor=actor or Actor("SYSTEM", "SYSTEM"),
        data=data,
        event_id=event_id,
        now=NOW,
    )


OFFER = {"siteId": "S1", "orgId": "O1", "plates": 40, "replyBy": "2026-12-19T12:10:00Z"}


def test_criterion_1_offer_reaches_only_the_site_incharge_on_all_channels(w):
    out = svc.notify(w.ports(), event("ShareOffered", "SH1", OFFER), now=NOW)
    assert out.created == 1
    [item] = w.inbox("si", "SITE_INCHARGE", "S1")["items"]
    assert item["type"] == "OFFER_NEW" and item["actionNeeded"] is True
    assert item["deepLink"] == "/offers?role=SITE_INCHARGE:S1"
    assert [u for u, _ in w.ws] == ["si"] and w.ws[0][1]["type"] == "notification.new"
    assert w.email.sent == [("si", "OFFER_NEW")] and w.push.sent == [("si", "OFFER_NEW")]
    stored = w.store.notification("si", item["notificationId"])
    assert stored["channelsSent"] == {"inApp": True, "email": True, "push": True}
    assert stored["ttl"] == int(NOW.timestamp()) + 30 * 24 * 3600
    for user in ("donor", "si-other", "si-left", "oa", "pa"):
        assert w.inbox(user, "SITE_INCHARGE", "S1")["items"] == []


def test_criterion_2_same_event_twice_gives_one_notification(w):
    e = event("ShareOffered", "SH1", OFFER)
    svc.notify(w.ports(), e, now=NOW)
    again = svc.notify(w.ports(), e, now=NOW + timedelta(seconds=5))
    assert (again.created, again.duplicates) == (0, 1)
    assert len(w.inbox("si", "SITE_INCHARGE", "S1")["items"]) == 1
    assert len(w.email.sent) == 1


def test_criterion_3_accept_closes_offer_and_reminder(w):
    svc.notify(w.ports(), event("ShareOffered", "SH1", OFFER, "E1"), now=NOW)
    svc.notify(w.ports(), event("OfferReminder", "SH1", {"siteId": "S1"}, "E2"), now=NOW)
    w.ws.clear()
    si = Actor("si", "SITE_INCHARGE:S1")
    later = NOW + timedelta(minutes=3)
    out = svc.notify(w.ports(), event("ShareAccepted", "SH1", OFFER, "E3", actor=si), now=later)
    assert out.closed == 2
    items = w.inbox("si", "SITE_INCHARGE", "S1")["items"]
    assert {i["type"] for i in items} == {"OFFER_NEW", "OFFER_REMINDER"}  # actor not told
    assert all(i["closedAt"].startswith("2026-12-19T12:03:00") for i in items)
    assert all(i["closedByRole"] == "SITE_INCHARGE:S1" for i in items)
    closed = [m for u, m in w.ws if m["type"] == "notification.closed"]
    assert len(closed) == 2 and all(u == "si" for u, m in w.ws if m in closed)
    # Closing twice is a no-op.
    again = svc.notify(w.ports(), event("ShareAccepted", "SH1", OFFER, "E4", actor=si), now=later)
    assert again.closed == 0


def test_criterion_10_no_sensitive_address_anywhere(w):
    w.put(
        {
            "pk": "LST#L1",
            "sk": "JOB#J1",
            "jobId": "J1",
            "shareId": "SH1",
            "listingId": "L1",
            "volunteerId": "vol",
            "state": "PICKED_UP",
            "siteId": "S1",
            "orgId": "O1",
        }
    )
    for i, (t, ent) in enumerate(
        [
            ("ShareOffered", "SH1"),
            ("JobPickedUp", "J1"),
            ("JobHandedOver", "J1"),
            ("HandoverNotConfirmed", "J1"),
        ]
    ):
        data = {**OFFER, "shareId": "SH1", "volunteerId": "vol"}
        svc.notify(w.ports(), event(t, ent, data, f"E{i}"), now=NOW)
    rows = w.ddb.scan(TableName=w.table)["Items"]
    notifs = [r for r in rows if r["sk"]["S"].startswith("NOTIF#")]
    assert notifs
    assert SENSITIVE_ADDRESS not in json.dumps(notifs)
    assert SENSITIVE_ADDRESS not in json.dumps(w.ws)


def test_channels_off_for_info_and_failures_do_not_block_in_app(w):
    w.email.fail = True
    svc.notify(w.ports(), event("ShareOffered", "SH1", OFFER), now=NOW)
    [item] = w.inbox("si", "SITE_INCHARGE", "S1")["items"]
    assert w.push.sent == [("si", "OFFER_NEW")]
    assert w.store.notification("si", item["notificationId"])["channelsSent"]["email"] is False
    svc.notify(w.ports(), event("ShareRejected", "SH1", OFFER, "E9"), now=NOW)
    assert len(w.push.sent) == 1  # info row: in-app only


def test_ws_failure_keeps_notification(w):
    ports = w.ports()
    ports.push_ws = lambda u, m: (_ for _ in ()).throw(RuntimeError("socket gone"))
    assert svc.notify(ports, event("ShareOffered", "SH1", OFFER), now=NOW).created == 1


def test_inbox_filters_read_and_read_all(w):
    svc.notify(w.ports(), event("ShareOffered", "SH1", OFFER, "E1"), now=NOW)
    svc.notify(w.ports(), event("ShareRejected", "SH1", OFFER, "E2"), now=NOW + timedelta(1))
    box = w.inbox("si", "SITE_INCHARGE", "S1")
    assert [i["type"] for i in box["items"]] == ["SHARE_REJECTED", "OFFER_NEW"]  # newest first
    assert box["unread"] == 2
    assert [
        i["type"] for i in w.inbox("si", "SITE_INCHARGE", "S1", action_needed=True)["items"]
    ] == ["OFFER_NEW"]
    first = box["items"][0]["notificationId"]
    read = svc.mark_read(w.store, user_id="si", notification_id=first, now=NOW)
    assert read["readAt"]
    assert len(w.inbox("si", "SITE_INCHARGE", "S1", unread=True)["items"]) == 1
    m = Membership(role="SITE_INCHARGE", scope_id="S1", status="ACTIVE")
    assert svc.read_all(w.store, user_id="si", membership=m, now=NOW) == {"read": 1}
    assert w.inbox("si", "SITE_INCHARGE", "S1")["unread"] == 0
    assert w.inbox("si", "VOLUNTEER", "O1")["items"] == []  # other role's inbox is separate


def test_cannot_read_someone_elses_notification(w):
    svc.notify(w.ports(), event("ShareOffered", "SH1", OFFER), now=NOW)
    nid = w.inbox("si", "SITE_INCHARGE", "S1")["items"][0]["notificationId"]
    with pytest.raises(ServiceError) as e:
        svc.mark_read(w.store, user_id="donor", notification_id=nid, now=NOW)
    assert e.value.status == 404


def test_expired_notifications_are_hidden(w):
    svc.notify(w.ports(), event("ShareOffered", "SH1", OFFER), now=NOW - timedelta(days=31))
    assert w.inbox("si", "SITE_INCHARGE", "S1")["items"] == []


def test_platform_admin_escalation_loads_admins(w):
    data = {"decision": "ACCEPT", "auditEntryId": "A1", "notifyPlatformAdmin": True}
    svc.notify(w.ports(), event("DecisionMade", "SH1", data), now=NOW)
    [item] = w.inbox("pa", "PLATFORM_ADMIN")["items"]
    assert item["actionNeeded"] and item["deepLink"] == "/admin?role=PLATFORM_ADMIN"


def test_handler_is_idempotent_on_event_id(w, rest_env, monkeypatch):
    monkeypatch.setattr(notifier_handler, "ports", w.ports)
    monkeypatch.setattr(notifier_handler, "utc_now", lambda: NOW)
    detail = event("ShareOffered", "SH1", OFFER, "EV-1").to_dict()
    assert notifier_handler.handler({"detail": detail}, None)["created"] == 1
    assert notifier_handler.handler({"detail": detail}, None) is None


def test_rest_inbox_read_and_read_all(w, rest_env, api_event):
    from annasetu.handlers.rest import notifications as api

    svc.notify(w.ports(), event("ShareOffered", "SH1", OFFER), now=NOW)
    role = {"X-Active-Role": "SITE_INCHARGE:S1"}

    def call(method, resource, path_params=None, query=None):
        ev = api_event(method, sub="si", headers=role, path_params=path_params)
        ev["resource"], ev["queryStringParameters"] = resource, query
        res = api.handler(ev, None)
        return res["statusCode"], json.loads(res["body"] or "null")

    status, box = call("GET", "/notifications", query={"actionNeeded": "true"})
    assert status == 200 and box["unread"] == 1
    nid = box["items"][0]["notificationId"]
    assert call("POST", "/notifications/{id}/read", {"id": nid})[0] == 200
    assert call("GET", "/notifications", query={"unread": "true"})[1]["items"] == []
    assert call("POST", "/notifications/read-all")[1] == {"read": 0}
    assert call("POST", "/notifications/{id}/read", {"id": "nope"})[0] == 404
