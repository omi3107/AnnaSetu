"""Site Outcome and reminders (jobs-tracking 09; criteria 16, 18; D53, D89)."""

from datetime import datetime, timedelta

import pytest

from annasetu.domain.audit import Actor
from annasetu.domain.meal_service import IST
from annasetu.domain.permissions import Membership
from annasetu.services.errors import ServiceError
from annasetu.services.jobs import (
    claim_share,
    confirm_delivery,
    get_job,
    handle_job_timer,
    handover,
    pickup,
    record_site_outcome,
)

YES = dict.fromkeys(("looksOk", "smellsOk", "containersClean", "dietsApart", "fssaiLabel"), True)
SITE = {
    "user_id": "u-S1",
    "membership": Membership("SITE_INCHARGE", "S1", "ACTIVE"),
    "actor": Actor("u-S1", "SITE_INCHARGE:S1"),
}


def at(jobs, minutes):
    return jobs.NOW + timedelta(minutes=minutes)


@pytest.fixture
def delivered(jobs):
    """One Job of 40 Plates, 38 picked up and Delivered at NOW + 45 min."""
    jobs.assess(cooked_minutes_ago=30)
    who = jobs.volunteer("u-a", plates=40)
    job_id = claim_share(jobs.ports(), jobs.share_id, **who, plates=40, now=at(jobs, 2))["jobId"]
    body = {"checklist": YES, "holdingState": "HOT", "platesActual": 38}
    pickup(jobs.ports(), job_id, **who, body=body, now=at(jobs, 20))
    handover(jobs.ports(), job_id, **who, body={"cannotPhotograph": "x"}, now=at(jobs, 40))
    confirm_delivery(jobs.ports(), job_id, **SITE, body={}, now=at(jobs, 45))
    return job_id


def outcome(jobs, job_id, minutes=120, **body):
    return record_site_outcome(jobs.ports(), job_id, **SITE, body=body, now=at(jobs, minutes))


def test_delivery_schedules_reminders_at_safe_until_and_9_ist(jobs, delivered):
    safe_until = datetime.fromisoformat(jobs.w.meta()["safeUntil"])
    first = jobs.timers.active[f"outcome-{delivered}-1"]
    second = jobs.timers.active[f"outcome-{delivered}-2"]
    assert first["at"] == safe_until  # criterion 16
    ist = second["at"].astimezone(IST)
    assert (ist.hour, ist.minute) == (9, 0)
    assert ist.date() == at(jobs, 45).astimezone(IST).date() + timedelta(days=1)
    assert second["at"] > at(jobs, 45)


def test_no_outcome_shows_not_recorded(jobs, delivered):
    view = get_job(jobs.ports(), delivered, user_id="u-S1", membership=SITE["membership"])
    assert view["siteOutcome"] == "NOT_RECORDED" and view["platesServed"] is None


def test_reminder_sends_while_no_outcome(jobs, delivered, events, audit_log):
    events()
    payload = jobs.timers.active[f"outcome-{delivered}-1"]
    assert handle_job_timer(jobs.ports(), payload, now=payload["at"]) == "REMINDED"
    assert [e["type"] for e in events()] == ["SiteOutcomeReminder"]
    assert "SITE_OUTCOME_REMINDER_SENT" in {a["action"] for a in audit_log()}


def test_served_records_once_and_cancels_reminders(jobs, delivered, events, audit_log):
    payload = dict(jobs.timers.active[f"outcome-{delivered}-2"])
    events()
    out = outcome(jobs, delivered, outcome="SERVED")
    assert out["siteOutcome"] == "SERVED" and out["platesServed"] == 38
    recorded = next(e for e in events() if e["type"] == "SiteOutcomeRecorded")
    assert recorded["data"]["platesServed"] == 38
    assert "SITE_OUTCOME_RECORDED" in {a["action"] for a in audit_log()}
    assert {f"outcome-{delivered}-1", f"outcome-{delivered}-2"} <= set(jobs.timers.cancelled)
    assert handle_job_timer(jobs.ports(), payload, now=payload["at"]) == "SKIPPED"
    with pytest.raises(ServiceError) as e:
        outcome(jobs, delivered, outcome="DISCARDED", reason="x")
    assert e.value.code == "OUTCOME_ALREADY_RECORDED"


def test_partly_served_and_discarded_need_a_reason(jobs, delivered):
    with pytest.raises(ServiceError) as e:
        outcome(jobs, delivered, outcome="DISCARDED")
    assert e.value.code == "REASON_REQUIRED"
    with pytest.raises(ServiceError) as e:
        outcome(jobs, delivered, outcome="PARTLY_SERVED", platesServed=38, reason="x")
    assert e.value.code == "VALIDATION_FAILED"
    out = outcome(jobs, delivered, outcome="PARTLY_SERVED", platesServed=30, reason="Fewer came")
    assert (out["siteOutcome"], out["platesServed"], out["outcomeReason"]) == (
        "PARTLY_SERVED",
        30,
        "Fewer came",
    )


def test_only_own_site_and_only_after_delivery(jobs, delivered):
    other = {**SITE, "membership": Membership("SITE_INCHARGE", "S9", "ACTIVE")}
    with pytest.raises(ServiceError) as e:
        record_site_outcome(
            jobs.ports(), delivered, **other, body={"outcome": "SERVED"}, now=at(jobs, 60)
        )
    assert e.value.status == 403
    who = jobs.volunteer("u-b", plates=10)
    jobs2 = jobs.ports().store.volunteer_jobs("u-a")
    assert jobs2[0]["state"] == "DELIVERED"
    with pytest.raises(ServiceError) as e:
        record_site_outcome(
            jobs.ports(), delivered, **who, body={"outcome": "SERVED"}, now=at(jobs, 60)
        )
    assert e.value.status == 403
