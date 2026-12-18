"""Decision recorder: Reason rules, Audit snapshot, DecisionMade event (D10, D61, D84)."""

from datetime import UTC, datetime

import pytest

from annasetu.domain.audit import Actor
from annasetu.domain.decision import DecisionError, VerdictSnapshot, record_decision

NOW = datetime(2026, 12, 19, 13, 0, tzinfo=UTC)
DONOR = Actor("u1", "DONOR:d1")


def snap(verdict="SAFE", expired=False, safe_until=datetime(2026, 12, 19, 16, 0, tzinfo=UTC)):
    return VerdictSnapshot(verdict, safe_until, expired, "safety_rules_v1")


def record(decision, reason=None, snapshot=None, now=NOW):
    return record_decision(
        step="LISTING_CONFIRM",
        listing_id="L1",
        entity="LISTING",
        entity_id="L1",
        actor=DONOR,
        decision=decision,
        reason=reason,
        snapshot=snapshot or snap(),
        now=now,
    )


def test_reject_without_reason_is_a_validation_error():
    with pytest.raises(DecisionError) as e:
        record("REJECT", "  ")
    assert e.value.code == "REASON_REQUIRED"


def test_unknown_decision_is_a_validation_error():
    with pytest.raises(DecisionError) as e:
        record("MAYBE", "x")
    assert e.value.code == "VALIDATION_FAILED"


def test_reason_longer_than_200_chars_is_a_validation_error():
    with pytest.raises(DecisionError) as e:
        record("REJECT", "x" * 201)
    assert e.value.code == "VALIDATION_FAILED"


@pytest.mark.parametrize(
    "snapshot", [snap("UNSAFE"), snap("CAUTION", expired=True)], ids=["unsafe", "expired"]
)
@pytest.mark.parametrize(("decision", "reason"), [(None, None), ("ACCEPT", None), ("ACCEPT", "")])
def test_unsafe_or_expired_needs_explicit_accept_with_reason(snapshot, decision, reason):
    with pytest.raises(DecisionError) as e:
        record(decision, reason, snapshot)
    assert e.value.code == "ACCEPT_REQUIRED"


def test_time_passing_counts_as_expired_even_before_the_flag_is_set():
    late = datetime(2026, 12, 19, 16, 0, tzinfo=UTC)
    with pytest.raises(DecisionError) as e:
        record("ACCEPT", None, snap("SAFE"), now=late)
    assert e.value.code == "ACCEPT_REQUIRED"


def test_accept_on_safe_without_reason_records_preset_reason():
    r = record("ACCEPT")
    assert r.audit.decision == "ACCEPT"
    assert r.audit.reason == "ACCEPTED_AS_ASSESSED"


def test_missing_decision_on_safe_means_accept():
    assert record(None).audit.decision == "ACCEPT"


def test_unsafe_accept_with_reason_is_recorded_and_flags_platform_admin():
    r = record("ACCEPT", "Shelter will reheat and serve now", snap("UNSAFE"))
    a = r.audit
    assert (a.action, a.decision, a.rules_version) == ("DECISION_MADE", "ACCEPT", "safety_rules_v1")
    assert a.reason == "Shelter will reheat and serve now"
    assert dict(a.snapshot) == {
        "step": "LISTING_CONFIRM",
        "verdict": "UNSAFE",
        "safeUntil": "2026-12-19T16:00:00.000Z",
        "expired": False,
        "rulesVersion": "safety_rules_v1",
    }
    e = r.event
    assert (e.type, e.listing_id, e.entity_id) == ("DecisionMade", "L1", "L1")
    assert e.data["notifyPlatformAdmin"] is True
    assert e.data["decision"] == "ACCEPT" and e.data["step"] == "LISTING_CONFIRM"


def test_reject_on_unsafe_does_not_notify_platform_admin():
    r = record("REJECT", "LOOKS_SPOILED", snap("UNSAFE"))
    assert r.event.data["notifyPlatformAdmin"] is False
    assert r.audit.reason == "LOOKS_SPOILED"


def test_reason_is_trimmed():
    assert record("REJECT", "  TOO_LITTLE_TIME ").audit.reason == "TOO_LITTLE_TIME"
