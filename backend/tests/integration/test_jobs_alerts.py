"""Volunteer alert loop (jobs-tracking 03; criteria 1, 6; D88, D89, ADR 0005)."""

from datetime import timedelta

from annasetu.handlers.events import jobs as jobs_events
from annasetu.services.jobs import alert_round, claim_share, handle_job_timer, release_job


def at(jobs, minutes):
    return jobs.NOW + timedelta(minutes=minutes)


def test_alerts_available_volunteers_only_and_schedules_next(jobs, events, audit_log):
    jobs.volunteer("u-on")
    jobs.volunteer("u-off", available=False)
    jobs.volunteer("u-other-org", org_id="O2")
    events()
    assert alert_round(jobs.ports(), jobs.share_id, now=at(jobs, 2)) == "ALERTED"
    [ev] = events()
    assert ev["type"] == "ShareNeedsVolunteers"
    assert ev["data"]["recipients"] == ["u-on"]  # criterion 1
    assert ev["data"]["platesUnclaimed"] == 150
    timer = jobs.timers.active[f"alert-{jobs.share_id}"]
    assert timer["at"] == at(jobs, 7) and timer["kind"] == "ALERT"  # 5 min (Safe-until 5 h away)
    assert "VOLUNTEERS_ALERTED" in {a["action"] for a in audit_log()}


def test_timer_realerts_while_unclaimed(jobs, events):
    jobs.volunteer("u-on")
    alert_round(jobs.ports(), jobs.share_id, now=at(jobs, 2))
    events()
    payload = jobs.timers.active[f"alert-{jobs.share_id}"]
    assert handle_job_timer(jobs.ports(), payload, now=at(jobs, 7)) == "ALERTED"
    assert events()[0]["data"]["round"] == 2


def test_full_claim_stops_alerts(jobs):
    v = jobs.volunteer("u-big", plates=150)
    alert_round(jobs.ports(), jobs.share_id, now=at(jobs, 2))
    claim_share(jobs.ports(), jobs.share_id, **v, plates=150, now=at(jobs, 3))
    assert f"alert-{jobs.share_id}" not in jobs.timers.active
    assert alert_round(jobs.ports(), jobs.share_id, now=at(jobs, 7)) == "STOPPED"


def test_cancelled_share_stops_alerts(jobs):
    jobs.w.put({**jobs.share(jobs.share_id), "state": "CANCELLED"})
    assert alert_round(jobs.ports(), jobs.share_id, now=at(jobs, 7)) == "STOPPED"
    assert f"alert-{jobs.share_id}" in jobs.timers.cancelled


def test_share_accepted_and_job_released_events_start_alerts(jobs, rest_env, monkeypatch, events):
    v = jobs.volunteer("u-a", plates=150)
    monkeypatch.setattr(jobs_events, "ports", jobs.ports)
    monkeypatch.setattr(jobs_events, "utc_now", lambda: at(jobs, 2))
    accepted = {"eventId": "e1", "type": "ShareAccepted", "entityId": jobs.share_id, "data": {}}
    assert jobs_events.handler({"detail": accepted}, None) == {"outcome": "ALERTED"}
    assert jobs_events.handler({"detail": accepted}, None) is None  # duplicate skipped
    job = claim_share(jobs.ports(), jobs.share_id, **v, plates=150, now=at(jobs, 3))
    release_job(jobs.ports(), job["jobId"], **v, reason="Flat tyre", now=at(jobs, 4))
    events()
    released = {"eventId": "e2", "type": "JobReleased", "data": {"shareId": jobs.share_id}}
    assert jobs_events.handler({"detail": released}, None) == {"outcome": "ALERTED"}  # criterion 6
    assert events()[0]["data"]["platesUnclaimed"] == 150
