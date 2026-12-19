"""Pickup Checklist and Decision (jobs-tracking 06; criteria 10, 11, 13, 18; D6, D85, D89)."""

from datetime import datetime, timedelta

import pytest

from annasetu.services.errors import ServiceError
from annasetu.services.jobs import claim_share, pickup

YES = {
    "looksOk": True,
    "smellsOk": True,
    "containersClean": True,
    "dietsApart": True,
    "fssaiLabel": True,
}


def at(jobs, minutes):
    return jobs.NOW + timedelta(minutes=minutes)


@pytest.fixture
def two_jobs(jobs):
    jobs.assess(cooked_minutes_ago=30)
    a, b = jobs.volunteer("u-a", plates=100), jobs.volunteer("u-b", plates=50)
    ja = claim_share(jobs.ports(), jobs.share_id, **a, plates=100, now=at(jobs, 2))
    jb = claim_share(jobs.ports(), jobs.share_id, **b, plates=50, now=at(jobs, 2))
    return {"a": (ja["jobId"], a), "b": (jb["jobId"], b)}


def do_pickup(jobs, who_job, minutes=20, **body):
    job_id, who = who_job
    body = {"checklist": YES, "holdingState": "HOT", "platesActual": 95, **body}
    return pickup(jobs.ports(), job_id, **who, body=body, now=at(jobs, minutes))


def test_all_yes_accept_picks_up(jobs, two_jobs, events, audit_log):
    events()
    out = do_pickup(jobs, two_jobs["a"])
    assert out["state"] == "PICKED_UP" and out["platesActual"] == 95 and out["leg"] == "DELIVERY"
    assert out["checklistReasons"] == []
    types = [e["type"] for e in events()]
    assert {"ListingReassessed", "JobPickedUp", "DecisionMade"} <= set(types)  # criterion 18
    actions = {a["action"] for a in audit_log()}
    assert {"JOB_PICKED_UP", "DECISION_MADE"} <= actions


def test_a_no_adds_caution_but_volunteer_can_still_accept(jobs, two_jobs, events):
    events()
    out = do_pickup(jobs, two_jobs["a"], checklist={**YES, "smellsOk": False})  # criterion 10
    assert out["state"] == "PICKED_UP"
    assert out["checklistReasons"] == [
        {"code": "PICKUP_CHECK_FAILED", "params": {"item": "smellsOk"}}
    ]
    picked = next(e for e in events() if e["type"] == "JobPickedUp")
    assert picked["data"]["caution"] is True


def test_room_temperature_reassessment_only_moves_safe_until_earlier(jobs, two_jobs):
    before = datetime.fromisoformat(jobs.w.meta()["safeUntil"])
    out = do_pickup(jobs, two_jobs["a"], holdingState="ROOM_TEMP")  # criterion 11
    after = datetime.fromisoformat(jobs.w.meta()["safeUntil"])
    assert after <= before
    do_pickup(jobs, two_jobs["b"], holdingState="HOT", platesActual=50, minutes=21)
    assert datetime.fromisoformat(jobs.w.meta()["safeUntil"]) == after  # never later again
    assert "safeUntilShortened" in out


def test_reject_at_pickup_alerts_others_and_does_not_replan(jobs, two_jobs, events, audit_log):
    share_before = jobs.share(jobs.share_id)
    events()
    out = do_pickup(jobs, two_jobs["a"], decision="REJECT", reason="Smells sour", platesActual=None)
    assert out["state"] == "REJECTED_AT_PICKUP"
    rejected = next(e for e in events() if e["type"] == "JobRejectedAtPickup")
    assert rejected["data"]["checkCarefully"] == ["u-b"]  # criterion 13
    share = jobs.share(jobs.share_id)
    assert share["platesUnclaimed"] == share_before["platesUnclaimed"] == 0  # not replanned
    assert len(jobs.w.shares()) == 1
    assert "JOB_REJECTED_AT_PICKUP" in {a["action"] for a in audit_log()}


def test_reject_needs_reason_and_checklist_needs_answers(jobs, two_jobs):
    with pytest.raises(ServiceError) as e:
        do_pickup(jobs, two_jobs["a"], decision="REJECT", reason=" ")
    assert e.value.code == "REASON_REQUIRED"
    with pytest.raises(ServiceError) as e:
        do_pickup(jobs, two_jobs["a"], checklist={"looksOk": True})
    assert e.value.code == "VALIDATION_FAILED"
    with pytest.raises(ServiceError) as e:
        do_pickup(jobs, two_jobs["a"], platesActual=101)
    assert e.value.code == "VALIDATION_FAILED"


def test_expired_food_needs_explicit_accept(jobs, two_jobs):
    late = 60 * 8  # well past Safe-until
    with pytest.raises(ServiceError) as e:
        do_pickup(jobs, two_jobs["a"], minutes=late)
    assert (e.value.status, e.value.code) == (422, "ACCEPT_REQUIRED")
    out = do_pickup(
        jobs, two_jobs["a"], minutes=late, decision="ACCEPT", reason="Still hot, checked"
    )
    assert out["state"] == "PICKED_UP"


def test_only_own_job_and_only_once(jobs, two_jobs):
    job_a, _ = two_jobs["a"]
    _, who_b = two_jobs["b"]
    with pytest.raises(ServiceError) as e:
        do_pickup(jobs, (job_a, who_b))
    assert e.value.status == 403
    do_pickup(jobs, two_jobs["a"])
    with pytest.raises(ServiceError) as e:
        do_pickup(jobs, two_jobs["a"])
    assert e.value.code == "INVALID_TRANSITION"


def test_last_job_rejected_closes_listing_and_cancels_clock(jobs, events):
    jobs.assess(cooked_minutes_ago=30)
    v = jobs.volunteer("u-all", plates=150)
    j = claim_share(jobs.ports(), jobs.share_id, **v, plates=150, now=at(jobs, 2))
    events()
    do_pickup(jobs, (j["jobId"], v), decision="REJECT", reason="Spoiled", platesActual=None)
    assert jobs.share(jobs.share_id)["state"] == "COMPLETED"
    assert jobs.w.meta()["state"] == "CLOSED"
    assert jobs.clock.cancelled == [jobs.LISTING]  # must-do: matching.cancel_clock
    assert {"ShareCompleted", "ListingClosed"} <= {e["type"] for e in events()}
