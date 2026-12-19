"""Hand-over, Delivery Decision and discard (jobs-tracking 08; criteria 8, 14, 15, 18)."""

from datetime import timedelta

import pytest

from annasetu.domain.audit import Actor
from annasetu.domain.permissions import Membership
from annasetu.services.errors import ServiceError
from annasetu.services.jobs import (
    claim_share,
    confirm_delivery,
    discard,
    handle_job_timer,
    handover,
    pickup,
    post_positions,
    start_trip,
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
def picked(jobs):
    """Two Jobs (100 + 50 Plates); the first is Picked Up with 95 Plates."""
    jobs.assess(cooked_minutes_ago=30)
    a, b = jobs.volunteer("u-a", plates=100), jobs.volunteer("u-b", plates=50)
    ja = claim_share(jobs.ports(), jobs.share_id, **a, plates=100, now=at(jobs, 2))["jobId"]
    jb = claim_share(jobs.ports(), jobs.share_id, **b, plates=50, now=at(jobs, 2))["jobId"]
    start_trip(jobs.ports(), ja, **a, now=at(jobs, 3))
    body = {"checklist": YES, "holdingState": "HOT", "platesActual": 95}
    pickup(jobs.ports(), ja, **a, body=body, now=at(jobs, 20))
    return {"a": (ja, a), "b": (jb, b)}


def photo(jobs, job_id):
    key = f"jobs/{job_id}/HANDOVER/01PHOTO.jpg"
    jobs.media.uploaded.add(key)
    return key


def hand_over(jobs, picked, minutes=40):
    job_id, who = picked["a"]
    return handover(
        jobs.ports(), job_id, **who, body={"photoKey": photo(jobs, job_id)}, now=at(jobs, minutes)
    )


def test_handover_stops_tracking_and_schedules_one_reminder(jobs, picked, events, audit_log):
    job_id, who = picked["a"]
    events()
    out = hand_over(jobs, picked)
    assert out["state"] == "HANDED_OVER" and out["leg"] is None
    assert jobs.timers.active[f"handover-{job_id}"]["at"] == at(jobs, 50)  # +10 min
    fix = {"lat": 28.6, "lng": 77.2, "at": at(jobs, 41).isoformat()}
    with pytest.raises(ServiceError) as e:  # criteria 8, 14
        post_positions(
            jobs.ports(),
            job_id,
            user_id=who["user_id"],
            membership=who["membership"],
            body={"positions": [fix]},
            now=at(jobs, 41),
        )
    assert e.value.code == "TRACKING_OFF"
    assert "JobHandedOver" in [x["type"] for x in events()]
    assert "JOB_HANDED_OVER" in {x["action"] for x in audit_log()}


def test_handover_needs_an_uploaded_photo_or_a_reason(jobs, picked):
    job_id, who = picked["a"]
    with pytest.raises(ServiceError) as e:
        handover(
            jobs.ports(),
            job_id,
            **who,
            body={"photoKey": f"jobs/{job_id}/HANDOVER/x.jpg"},
            now=at(jobs, 40),
        )
    assert e.value.code == "VALIDATION_FAILED"
    out = handover(
        jobs.ports(), job_id, **who, body={"cannotPhotograph": "Camera broke"}, now=at(jobs, 40)
    )
    assert out["state"] == "HANDED_OVER"


def test_only_own_volunteer_and_only_after_pickup(jobs, picked):
    job_id, _ = picked["a"]
    other_id, other = picked["b"]
    with pytest.raises(ServiceError) as e:
        handover(jobs.ports(), job_id, **other, body={"cannotPhotograph": "x"}, now=at(jobs, 40))
    assert e.value.status == 403
    with pytest.raises(ServiceError) as e:
        handover(jobs.ports(), other_id, **other, body={"cannotPhotograph": "x"}, now=at(jobs, 40))
    assert e.value.code == "INVALID_TRANSITION"


def test_reminder_goes_once_and_only_while_unconfirmed(jobs, picked, events):
    job_id, _ = picked["a"]
    hand_over(jobs, picked)
    events()
    payload = jobs.timers.active[f"handover-{job_id}"]
    assert handle_job_timer(jobs.ports(), payload, now=at(jobs, 50)) == "REMINDED"
    assert [x["type"] for x in events()] == ["HandoverNotConfirmed"]
    assert handle_job_timer(jobs.ports(), payload, now=at(jobs, 51)) == "SKIPPED"


def test_reminder_skipped_after_confirmation(jobs, picked):
    job_id, _ = picked["a"]
    hand_over(jobs, picked)
    payload = dict(jobs.timers.active[f"handover-{job_id}"])
    confirm_delivery(jobs.ports(), job_id, **SITE, body={}, now=at(jobs, 45))
    assert f"handover-{job_id}" in jobs.timers.cancelled
    assert handle_job_timer(jobs.ports(), payload, now=at(jobs, 50)) == "SKIPPED"


def test_confirm_delivers_actual_plates(jobs, picked, events, audit_log):
    job_id, _ = picked["a"]
    hand_over(jobs, picked)
    events()
    out = confirm_delivery(jobs.ports(), job_id, **SITE, body={}, now=at(jobs, 45))
    assert out["state"] == "DELIVERED"  # criterion 15
    job = jobs.ports().store.job(job_id)
    assert job["platesDelivered"] == 95 and job["deliveredAt"]
    delivered = next(x for x in events() if x["type"] == "JobDelivered")
    assert delivered["data"]["plates"] == 95  # Impact counts actual Plates (D46)
    actions = {x["action"] for x in audit_log()}
    assert {"JOB_DELIVERED", "DECISION_MADE"} <= actions


def test_handover_alone_never_counts(jobs, picked, events):
    hand_over(jobs, picked)
    assert "JobDelivered" not in [x["type"] for x in events()]
    assert not jobs.ports().store.job(picked["a"][0]).get("platesDelivered")


def test_site_rejects_on_arrival_discards(jobs, picked, events):
    job_id, _ = picked["a"]
    hand_over(jobs, picked)
    events()
    with pytest.raises(ServiceError) as e:
        confirm_delivery(
            jobs.ports(), job_id, **SITE, body={"decision": "REJECT"}, now=at(jobs, 45)
        )
    assert e.value.code == "REASON_REQUIRED"
    body = {"decision": "REJECT", "reason": "Smells sour"}
    out = confirm_delivery(jobs.ports(), job_id, **SITE, body=body, now=at(jobs, 45))
    assert out["state"] == "DISCARDED"
    discarded = next(x for x in events() if x["type"] == "JobDiscarded")
    assert discarded["data"]["by"] == "SITE" and discarded["data"]["reason"] == "Smells sour"


def test_expired_food_needs_explicit_accept_with_reason(jobs, picked):
    job_id, _ = picked["a"]
    hand_over(jobs, picked)
    late = at(jobs, 60 * 24)
    with pytest.raises(ServiceError) as e:
        confirm_delivery(jobs.ports(), job_id, **SITE, body={}, now=late)
    assert e.value.code == "ACCEPT_REQUIRED"
    body = {"decision": "ACCEPT", "reason": "Reheated and checked"}
    assert confirm_delivery(jobs.ports(), job_id, **SITE, body=body, now=late)["state"] == (
        "DELIVERED"
    )


def test_other_site_and_volunteer_cannot_confirm(jobs, picked):
    job_id, who = picked["a"]
    hand_over(jobs, picked)
    other = {**SITE, "membership": Membership("SITE_INCHARGE", "S9", "ACTIVE")}
    for person in (other, who):
        with pytest.raises(ServiceError) as e:
            confirm_delivery(jobs.ports(), job_id, **person, body={}, now=at(jobs, 45))
        assert e.value.status == 403


def test_volunteer_discards_in_transit(jobs, picked, events, audit_log):
    job_id, who = picked["a"]
    with pytest.raises(ServiceError) as e:
        discard(jobs.ports(), job_id, **who, body={}, now=at(jobs, 30))
    assert e.value.code == "REASON_REQUIRED"
    with pytest.raises(ServiceError) as e:  # Site rejects via confirm-delivery instead
        discard(jobs.ports(), job_id, **SITE, body={"reason": "x"}, now=at(jobs, 30))
    assert e.value.status == 403
    out = discard(
        jobs.ports(), job_id, **who, body={"reason": "Container spilled"}, now=at(jobs, 30)
    )
    assert out["state"] == "DISCARDED"
    assert "JOB_DISCARDED" in {x["action"] for x in audit_log()}


def test_last_job_delivered_closes_listing_and_cancels_clock(jobs, picked):
    job_id, _ = picked["a"]
    other_id, other = picked["b"]
    body = {"checklist": YES, "holdingState": "HOT", "platesActual": 50}
    pickup(jobs.ports(), other_id, **other, body=body, now=at(jobs, 21))
    hand_over(jobs, picked)
    confirm_delivery(jobs.ports(), job_id, **SITE, body={}, now=at(jobs, 45))
    assert jobs.w.meta()["state"] != "CLOSED"
    handover(jobs.ports(), other_id, **other, body={"cannotPhotograph": "x"}, now=at(jobs, 46))
    confirm_delivery(jobs.ports(), other_id, **SITE, body={}, now=at(jobs, 47))
    assert jobs.share(jobs.share_id)["state"] == "COMPLETED"
    assert jobs.w.meta()["state"] == "CLOSED"
    assert jobs.clock.cancelled == [jobs.LISTING]  # must-do: matching.cancel_clock


def test_site_sees_handover_photo_to_confirm(jobs, picked):
    from annasetu.services.jobs import site_jobs

    job_id, _ = picked["a"]
    hand_over(jobs, picked)
    items = site_jobs(
        jobs.ports(), "S1", user_id="u-S1", membership=SITE["membership"], now=at(jobs, 41)
    )["items"]
    mine = next(j for j in items if j["jobId"] == job_id)
    assert mine["state"] == "HANDED_OVER" and mine["handedOverAt"]
    assert mine["handoverPhotoUrl"] == f"https://get/jobs/{job_id}/HANDOVER/01PHOTO.jpg"
