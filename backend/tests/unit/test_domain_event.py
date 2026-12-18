from datetime import UTC, datetime

import pytest

from annasetu.domain.audit import Actor
from annasetu.domain.events import DomainEvent

NOW = datetime(2026, 12, 19, 15, 0, 5, 120_000, tzinfo=UTC)


def make(**overrides):
    fields = dict(
        type="ShareAccepted",
        listing_id="01JLST",
        entity_id="01JSHR",
        actor=Actor(user_id="u-1", role="SITE_INCHARGE"),
        data={"platesAccepted": 150},
        now=NOW,
    )
    fields.update(overrides)
    return DomainEvent.create(**fields)


def test_event_has_d84_envelope():
    e = make(event_id="01JEVT")
    assert e.to_dict() == {
        "eventId": "01JEVT",
        "type": "ShareAccepted",
        "version": 1,
        "at": "2026-12-19T15:00:05.120Z",
        "listingId": "01JLST",
        "entityId": "01JSHR",
        "actor": {"userId": "u-1", "role": "SITE_INCHARGE"},
        "data": {"platesAccepted": 150},
    }


def test_each_event_gets_a_new_id():
    assert make().event_id != make().event_id


def test_round_trips_from_dict():
    e = make()
    assert DomainEvent.from_dict(e.to_dict()) == e


@pytest.mark.parametrize("bad", ["", "shareAccepted", "Share Accepted", "SHARE_ACCEPTED"])
def test_type_is_pascal_case(bad):
    with pytest.raises(ValueError, match="type"):
        make(type=bad)
