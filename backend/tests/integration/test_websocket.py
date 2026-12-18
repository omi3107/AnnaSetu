"""WebSocket base: connect, subscribe rules (D27), push and stale cleanup (ticket 05)."""

import json

import pytest

from annasetu.adapters.connections import ConnectionStore, subject_key
from annasetu.adapters.listing_access import ListingAccessReader
from annasetu.adapters.ws_push import message, push_to_subscribers
from annasetu.domain.roles import ActiveRole
from annasetu.handlers.websocket.connect import connect
from annasetu.handlers.websocket.disconnect import disconnect
from annasetu.handlers.websocket.messages import handle

NOW = 1_800_000_000


def s(v):
    return {"S": v}


@pytest.fixture
def seeded(ddb, core_table):
    """Listing L1 (Donor D1) → Share S1 to SITE1 (ORG1) → Job J1 for vol-1."""
    items = [
        {"pk": s("LST#L1"), "sk": s("META"), "donorId": s("D1")},
        {
            "pk": s("LST#L1"),
            "sk": s("SHARE#S1"),
            "shareId": s("S1"),
            "siteId": s("SITE1"),
            "orgId": s("ORG1"),
        },
        {
            "pk": s("LST#L1"),
            "sk": s("JOB#J1"),
            "jobId": s("J1"),
            "siteId": s("SITE1"),
            "orgId": s("ORG1"),
            "volunteerId": s("vol-1"),
            "gsi7pk": s("ENTITY#J1"),
            "gsi7sk": s("META"),
        },
    ]
    for item in items:
        ddb.put_item(TableName=core_table, Item=item)


@pytest.fixture
def clock():
    return {"now": NOW}


@pytest.fixture
def store(ddb, connections_table, clock):
    return ConnectionStore(ddb, table=connections_table, clock=lambda: clock["now"])


@pytest.fixture
def reader(ddb, core_table, seeded):
    return ListingAccessReader(ddb, table=core_table)


def ws_event(connection_id, role, scope=None, user="u-x", body=None):
    return {
        "requestContext": {
            "connectionId": connection_id,
            "authorizer": {"userId": user, "role": role, "scopeId": scope or ""},
        },
        "body": json.dumps(body) if body is not None else None,
    }


def send(store, reader, connection_id, body, **who):
    res = handle(ws_event(connection_id, body=body, **who), store=store, reader=reader)
    assert res["statusCode"] == 200
    return json.loads(res["body"])


class FakeSender:
    def __init__(self, gone=()):
        self.gone, self.sent = set(gone), []

    def send(self, connection_id, msg):
        if connection_id in self.gone:
            return False
        self.sent.append((connection_id, msg))
        return True


@pytest.mark.parametrize(
    "who",
    [
        dict(role="DONOR", scope="D1"),
        dict(role="SITE_INCHARGE", scope="SITE1"),
        dict(role="ORG_ADMIN", scope="ORG1"),
        dict(role="VOLUNTEER", scope="ORG1", user="vol-1"),
        dict(role="PLATFORM_ADMIN"),
    ],
)
def test_allowed_roles_can_subscribe_to_listing_and_job(store, reader, who):
    assert send(store, reader, "c1", {"action": "subscribe", "listingId": "L1"}, **who) == {
        "type": "subscribed",
        "data": {"listingId": "L1"},
    }
    assert send(store, reader, "c1", {"action": "subscribe", "jobId": "J1"}, **who)["type"] == (
        "subscribed"
    )
    assert store.subscribers(subject_key(listing_id="L1")) == ["c1"]
    assert store.subscribers(subject_key(job_id="J1")) == ["c1"]


@pytest.mark.parametrize(
    "who",
    [
        dict(role="DONOR", scope="D2"),
        dict(role="SITE_INCHARGE", scope="SITE9"),
        dict(role="ORG_ADMIN", scope="ORG9"),
        dict(role="VOLUNTEER", scope="ORG1", user="vol-2"),
    ],
)
def test_refused_for_items_the_role_may_not_see(store, reader, who):
    for body in (
        {"action": "subscribe", "listingId": "L1"},
        {"action": "subscribe", "jobId": "J1"},
    ):
        out = send(store, reader, "c1", body, **who)
        assert out["type"] == "error" and out["data"]["code"] == "NOT_FOUND"
    assert store.subscribers("LST#L1") == [] and store.subscribers("JOB#J1") == []


def test_unknown_items_look_the_same_as_hidden_ones(store, reader):
    for body in (
        {"action": "subscribe", "listingId": "NOPE"},
        {"action": "subscribe", "jobId": "NOPE"},
    ):
        out = send(store, reader, "c1", body, role="PLATFORM_ADMIN")
        assert out["data"]["code"] == "NOT_FOUND"


@pytest.mark.parametrize(
    "body",
    [
        {"action": "subscribe"},
        {"action": "subscribe", "listingId": "L1", "jobId": "J1"},
        {"action": "subscribe", "listingId": 5},
        {"action": "dance"},
    ],
)
def test_bad_requests_are_validation_errors(store, reader, body):
    out = send(store, reader, "c1", body, role="PLATFORM_ADMIN")
    assert out["data"]["code"] == "VALIDATION_FAILED"


def test_non_json_body_is_rejected(store, reader):
    event = ws_event("c1", role="PLATFORM_ADMIN")
    event["body"] = "{not json"
    out = json.loads(handle(event, store=store, reader=reader)["body"])
    assert out["data"]["code"] == "VALIDATION_FAILED"


def test_ping_pongs(store, reader):
    assert send(store, reader, "c1", {"action": "ping"}, role="DONOR", scope="D1") == {
        "type": "pong"
    }


def test_unsubscribe_stops_delivery(store, reader):
    send(store, reader, "c1", {"action": "subscribe", "listingId": "L1"}, role="DONOR", scope="D1")
    send(
        store, reader, "c1", {"action": "unsubscribe", "listingId": "L1"}, role="DONOR", scope="D1"
    )
    assert store.subscribers("LST#L1") == []


def test_connect_saves_connection_with_ttl(store, ddb, connections_table):
    connect(ws_event("c1", role="SITE_INCHARGE", scope="SITE1", user="u1"), store=store)
    item = ddb.get_item(TableName=connections_table, Key={"pk": s("CONN#c1"), "sk": s("META")})[
        "Item"
    ]
    assert item["userId"] == s("u1") and item["role"] == s("SITE_INCHARGE")
    assert item["scopeId"] == s("SITE1")
    assert int(item["ttl"]["N"]) == NOW + 24 * 3600


def test_disconnect_removes_connection_and_subscriptions(store, reader, ddb, connections_table):
    connect(ws_event("c1", role="DONOR", scope="D1"), store=store)
    send(store, reader, "c1", {"action": "subscribe", "listingId": "L1"}, role="DONOR", scope="D1")
    disconnect(ws_event("c1", role="DONOR", scope="D1"), store=store)
    assert ddb.scan(TableName=connections_table)["Items"] == []


def test_push_reaches_all_subscribers_and_cleans_up_gone_ones(store, ddb, connections_table):
    for c in ("c1", "c2", "c3"):
        store.save(c, ActiveRole(user_id=f"u-{c}", role="PLATFORM_ADMIN", scope_id=None))
        store.subscribe(c, "LST#L1")
    store.subscribe("c1", "JOB#J1")
    sender = FakeSender(gone={"c2"})
    msg = message("listing.stateChanged", {"state": "MATCHED"}, listing_id="L1")

    result = push_to_subscribers(store, sender, "LST#L1", msg)

    assert (result.sent, result.removed) == (2, 1)
    assert sorted(c for c, _ in sender.sent) == ["c1", "c3"]
    assert sender.sent[0][1]["listingId"] == "L1" and sender.sent[0][1]["type"] == (
        "listing.stateChanged"
    )
    assert sorted(store.subscribers("LST#L1")) == ["c1", "c3"]
    keys = {i["pk"]["S"] for i in ddb.scan(TableName=connections_table)["Items"]}
    assert "CONN#c2" not in keys


def test_push_ignores_expired_subscriptions(store, clock):
    store.subscribe("old", "LST#L1")
    clock["now"] += 25 * 3600  # TTL deletion is lazy; never push to expired rows
    store.subscribe("new", "LST#L1")
    sender = FakeSender()
    push_to_subscribers(store, sender, "LST#L1", message("x.y", {}))
    assert [c for c, _ in sender.sent] == ["new"]


def test_one_failing_send_does_not_stop_the_rest(store):
    class Boom(FakeSender):
        def send(self, connection_id, msg):
            if connection_id == "c1":
                raise RuntimeError("network")
            return super().send(connection_id, msg)

    store.subscribe("c1", "LST#L1")
    store.subscribe("c2", "LST#L1")
    result = push_to_subscribers(store, Boom(), "LST#L1", message("x.y", {}))
    assert (result.sent, result.failed) == (1, 1)
