from datetime import UTC, datetime

import pytest

from annasetu.domain.audit import SYSTEM_ACTOR, Actor, AuditEntry

NOW = datetime(2026, 12, 19, 15, 0, tzinfo=UTC)


def entry(**overrides):
    fields = dict(
        listing_id="01JLST",
        entity="SHARE",
        entity_id="01JSHR",
        action="SHARE_ACCEPTED",
        actor=Actor(user_id="u-1", role="SITE_INCHARGE"),
        rules_version="match_weights_v1",
        from_state="OFFERED",
        to_state="ACCEPTED",
        snapshot={"platesAccepted": 150},
        now=NOW,
    )
    fields.update(overrides)
    return AuditEntry.create(**fields)


def test_create_stamps_time_and_sortable_id():
    e = entry()
    assert e.at == "2026-12-19T15:00:00.000Z"
    assert len(e.entry_id) == 26


def test_decision_needs_a_reason():
    with pytest.raises(ValueError, match="reason"):
        entry(decision="REJECT", reason="  ")
    assert entry(decision="REJECT", reason="Too far").reason == "Too far"


def test_decision_must_be_accept_or_reject():
    with pytest.raises(ValueError, match="decision"):
        entry(decision="MAYBE", reason="x")


def test_action_is_required():
    with pytest.raises(ValueError, match="action"):
        entry(action="")


def test_system_actor_for_automatic_steps():
    e = entry(actor=SYSTEM_ACTOR, action="SHARE_TIMED_OUT")
    assert e.actor.role == "SYSTEM"


def test_snapshot_is_read_only():
    e = entry()
    with pytest.raises(TypeError):
        e.snapshot["platesAccepted"] = 1  # type: ignore[index]
