"""Consumers skip duplicate deliveries by event id (ticket 04, D84)."""

import pytest

from annasetu.adapters.idempotency import IdempotencyStore, idempotent_consumer


@pytest.fixture
def store(ddb, core_table):
    return IdempotencyStore(ddb, table=core_table, clock=lambda: 1_000)


def eb_event(event_id):
    return {
        "detail-type": "ShareAccepted",
        "detail": {"eventId": event_id, "type": "ShareAccepted"},
    }


def test_claim_once_per_consumer(store):
    assert store.claim("notifier", "E1") is True
    assert store.claim("notifier", "E1") is False
    assert store.claim("share-workflow", "E1") is True  # other consumers are independent


def test_claim_expires_with_ttl(store, ddb, core_table):
    store.claim("notifier", "E1")
    item = ddb.get_item(
        TableName=core_table, Key={"pk": {"S": "EVT#E1"}, "sk": {"S": "CONSUMER#notifier"}}
    )["Item"]
    assert int(item["ttl"]["N"]) == 1_000 + 7 * 24 * 3600


def test_decorated_handler_runs_once_for_duplicates(store):
    calls = []

    @idempotent_consumer(store, "notifier")
    def handler(event, context):
        calls.append(event["detail"]["eventId"])
        return "done"

    assert handler(eb_event("E1"), None) == "done"
    assert handler(eb_event("E1"), None) is None
    assert handler(eb_event("E2"), None) == "done"
    assert calls == ["E1", "E2"]


def test_failed_work_releases_claim_so_retry_runs(store):
    attempts = []

    @idempotent_consumer(store, "notifier")
    def handler(event, context):
        attempts.append(1)
        if len(attempts) == 1:
            raise RuntimeError("downstream down")

    with pytest.raises(RuntimeError):
        handler(eb_event("E1"), None)
    handler(eb_event("E1"), None)  # EventBridge retry
    assert len(attempts) == 2
