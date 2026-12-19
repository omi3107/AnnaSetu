"""Live screen updates: domain events → `listing.changed` / `job.changed` to subscribers."""

import pytest

from annasetu.adapters import wiring
from annasetu.adapters.connections import ConnectionStore
from annasetu.domain.roles import ActiveRole
from annasetu.handlers.events import live_updates


class FakeSender:
    def __init__(self):
        self.sent = []

    def send(self, connection_id, message):
        self.sent.append((connection_id, message))
        return True


@pytest.fixture
def live(ddb, connections_table, monkeypatch):
    store = ConnectionStore(ddb, table=connections_table)
    sender = FakeSender()
    monkeypatch.setenv("WS_ENDPOINT", "https://ws.example")
    monkeypatch.setattr(wiring, "connection_store", lambda: store)
    monkeypatch.setattr(wiring, "ws_sender", lambda: sender)
    for conn, user in (("c-donor", "d"), ("c-vol", "v"), ("c-other", "o")):
        store.save(conn, ActiveRole(user_id=user, role="DONOR", scope_id="x"))
    store.subscribe("c-donor", "LST#L1")
    store.subscribe("c-vol", "JOB#J1")
    store.subscribe("c-other", "LST#L2")
    return sender


def run(detail):
    return live_updates.handler({"detail": detail}, None)


def test_listing_and_job_subscribers_hear_ids_only(live):
    out = run(
        {
            "type": "JobPickedUp",
            "listingId": "L1",
            "entityId": "J1",
            "data": {"pickupAddress": "secret lane"},
        }
    )
    assert out == {"sent": 2}
    by_conn = {c: m for c, m in live.sent}
    assert set(by_conn) == {"c-donor", "c-vol"}  # not the other Listing's watcher
    assert by_conn["c-donor"]["type"] == "listing.changed"
    assert by_conn["c-donor"]["data"] == {"event": "JobPickedUp", "listingId": "L1"}
    assert by_conn["c-vol"]["type"] == "job.changed"
    assert "secret lane" not in repr(live.sent)


def test_listing_event_does_not_push_to_job_subject(live):
    assert run({"type": "ListingReassessed", "listingId": "L1", "entityId": "L1"}) == {"sent": 1}
    assert [c for c, _ in live.sent] == ["c-donor"]


def test_no_websocket_env_is_a_no_op(live, monkeypatch):
    monkeypatch.delenv("WS_ENDPOINT")
    assert run({"type": "ShareOffered", "listingId": "L1", "entityId": "S1"}) == {"sent": 2}
    assert live.sent == []


def test_push_failure_is_swallowed(live, monkeypatch):
    def boom():
        raise RuntimeError("down")

    monkeypatch.setattr(wiring, "ws_sender", boom)
    assert run({"type": "ShareOffered", "listingId": "L1", "entityId": "S1"}) == {"sent": 0}
