"""Unit of work: state change + Audit entry in one transaction, then publish (ticket 04)."""

import json

import pytest
from botocore.exceptions import ClientError

from annasetu.adapters.dynamo_codec import from_item
from annasetu.adapters.event_publisher import EventBridgePublisher
from annasetu.adapters.unit_of_work import ConflictError, Create, UnitOfWork, Update
from annasetu.domain.audit import Actor, AuditEntry
from annasetu.domain.events import DomainEvent

SITE = Actor(user_id="u-site", role="SITE_INCHARGE")
SHARE_KEY = {"pk": "LST#L1", "sk": "SHARE#S1"}


@pytest.fixture
def publisher(events_client, sqs_client, domain_bus, dead_letter_url):
    return EventBridgePublisher(
        events_client,
        sqs_client,
        bus_name=domain_bus["name"],
        dead_letter_url=dead_letter_url,
        sleep=lambda _s: None,
    )


@pytest.fixture
def uow(ddb, core_table, audit_table, publisher):
    return UnitOfWork(ddb, core_table=core_table, audit_table=audit_table, publisher=publisher)


@pytest.fixture
def offered_share(uow):
    uow.commit(
        changes=[Create(key=SHARE_KEY, item={"state": "OFFERED", "platesOffered": 150})],
        audit=[audit("SHARE_OFFERED", actor=Actor("SYSTEM", "SYSTEM"), to_state="OFFERED")],
    )


def audit(action, actor=SITE, **kw):
    return AuditEntry.create(
        listing_id="L1",
        entity="SHARE",
        entity_id="S1",
        action=action,
        actor=actor,
        rules_version="match_weights_v1",
        **kw,
    )


def accept(expected_version=1):
    return Update(
        key=SHARE_KEY,
        expected_version=expected_version,
        expect={"state": "OFFERED"},
        set={"state": "ACCEPTED", "platesAccepted": 150},
    )


def accepted_event():
    return DomainEvent.create(
        type="ShareAccepted", listing_id="L1", entity_id="S1", actor=SITE, data={"plates": 150}
    )


def get_share(ddb, core_table):
    return from_item(
        ddb.get_item(TableName=core_table, Key={k: {"S": v} for k, v in SHARE_KEY.items()})["Item"]
    )


def audit_rows(ddb, audit_table):
    rows = ddb.query(
        TableName=audit_table,
        KeyConditionExpression="pk = :p",
        ExpressionAttributeValues={":p": {"S": "LST#L1"}},
    )["Items"]
    return [from_item(r) for r in rows]


def test_change_and_audit_saved_together_then_event_published(
    uow, offered_share, ddb, core_table, audit_table, drain, domain_bus
):
    drain(domain_bus["capture_url"])
    event = accepted_event()

    result = uow.commit(
        changes=[accept()],
        audit=[
            audit(
                "SHARE_ACCEPTED",
                from_state="OFFERED",
                to_state="ACCEPTED",
                decision="ACCEPT",
                reason="Need tonight",
                snapshot={"plates": 150},
            )
        ],
        events=[event],
    )

    share = get_share(ddb, core_table)
    assert share["state"] == "ACCEPTED" and share["version"] == 2
    # Same-millisecond entries sort by random ULID bits: select by action, not position.
    (entry,) = [r for r in audit_rows(ddb, audit_table) if r["action"] == "SHARE_ACCEPTED"]
    assert entry["action"] == "SHARE_ACCEPTED"
    assert entry["actorUserId"] == "u-site" and entry["actorRole"] == "SITE_INCHARGE"
    assert entry["rulesVersion"] == "match_weights_v1"
    assert entry["snapshot"] == {"plates": 150}
    assert entry["byActorPk"] == "USER#u-site"
    assert result.publish.published == [event.event_id]
    (published,) = drain(domain_bus["capture_url"])
    assert published["detail-type"] == "ShareAccepted"
    assert published["detail"]["eventId"] == event.event_id


def test_version_conflict_saves_nothing_and_publishes_nothing(
    uow, offered_share, ddb, core_table, audit_table, drain, domain_bus
):
    drain(domain_bus["capture_url"])
    before = len(audit_rows(ddb, audit_table))

    with pytest.raises(ConflictError) as err:
        uow.commit(
            changes=[accept(expected_version=7)],
            audit=[audit("SHARE_ACCEPTED")],
            events=[accepted_event()],
        )

    assert "ConditionalCheckFailed" in err.value.reasons
    assert get_share(ddb, core_table)["state"] == "OFFERED"
    assert len(audit_rows(ddb, audit_table)) == before
    assert drain(domain_bus["capture_url"]) == []


def test_second_accept_loses_first_accept_wins(uow, offered_share):
    uow.commit(changes=[accept()], audit=[audit("SHARE_ACCEPTED")])
    with pytest.raises(ConflictError):
        # Stale reader: still thinks version 1 / OFFERED.
        uow.commit(changes=[accept()], audit=[audit("SHARE_ACCEPTED")])


def test_create_refuses_existing_key(uow, offered_share):
    with pytest.raises(ConflictError):
        uow.commit(
            changes=[Create(key=SHARE_KEY, item={"state": "OFFERED"})],
            audit=[audit("SHARE_OFFERED")],
        )


def test_remove_drops_sparse_index_attribute(uow, ddb, core_table):
    uow.commit(
        changes=[
            Create(
                key=SHARE_KEY,
                item={"state": "ACCEPTED", "gsi4pk": "ORG#O1#OPENSHARES", "gsi4sk": "t"},
            )
        ],
        audit=[audit("SHARE_ACCEPTED")],
    )
    uow.commit(
        changes=[
            Update(
                key=SHARE_KEY,
                expected_version=1,
                set={"platesUnclaimed": 0},
                remove=["gsi4pk", "gsi4sk"],
            )
        ],
        audit=[audit("PLATES_CLAIMED")],
    )
    share = get_share(ddb, core_table)
    assert "gsi4pk" not in share and share["platesUnclaimed"] == 0


def test_publish_failure_keeps_saved_change_and_dead_letters_event(
    ddb, core_table, audit_table, events_client, sqs_client, dead_letter_url, offered_share, drain
):
    broken = EventBridgePublisher(
        events_client,
        sqs_client,
        bus_name="no-such-bus",
        dead_letter_url=dead_letter_url,
        sleep=lambda _s: None,
    )
    uow = UnitOfWork(ddb, core_table=core_table, audit_table=audit_table, publisher=broken)
    event = accepted_event()

    result = uow.commit(changes=[accept()], audit=[audit("SHARE_ACCEPTED")], events=[event])

    assert get_share(ddb, core_table)["state"] == "ACCEPTED"
    assert result.publish.dead_lettered == [event.event_id]
    (dead,) = drain(dead_letter_url)
    assert dead["reason"] == "PUBLISH_FAILED"
    assert json.loads(dead["entry"]["Detail"])["eventId"] == event.event_id


def test_publisher_crash_never_fails_the_commit(ddb, core_table, audit_table, offered_share):
    class Exploding:
        def publish(self, events):
            raise RuntimeError("boom")

    uow = UnitOfWork(ddb, core_table=core_table, audit_table=audit_table, publisher=Exploding())
    uow.commit(changes=[accept()], audit=[audit("SHARE_ACCEPTED")], events=[accepted_event()])
    assert get_share(ddb, core_table)["state"] == "ACCEPTED"


def test_audit_entries_are_never_overwritten(uow, ddb, audit_table, offered_share):
    entry = audit("SHARE_ACCEPTED")
    uow.commit(changes=[accept()], audit=[entry])
    with pytest.raises(ConflictError):
        uow.commit(
            changes=[Update(key=SHARE_KEY, expected_version=2, set={"note": "x"})],
            audit=[entry],  # same entry id again
        )


def test_requires_an_audit_entry(uow):
    with pytest.raises(ValueError, match="Audit"):
        uow.commit(changes=[accept()], audit=[])


def test_other_dynamodb_errors_propagate(ddb, audit_table, publisher):
    uow = UnitOfWork(ddb, core_table="missing", audit_table=audit_table, publisher=publisher)
    with pytest.raises(ClientError):
        uow.commit(changes=[accept()], audit=[audit("SHARE_ACCEPTED")])
