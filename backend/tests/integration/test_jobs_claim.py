"""Open Shares, Claim and release (jobs-tracking 02; criteria 2–7, 18; D27, D88)."""

from datetime import timedelta

import pytest

from annasetu.services.errors import ServiceError
from annasetu.services.jobs import claim_share, get_job, my_jobs, open_shares, release_job


def later(jobs, minutes=5):
    return jobs.NOW + timedelta(minutes=minutes)


def do_claim(jobs, who, plates, share_id=None):
    return claim_share(
        jobs.ports(), share_id or jobs.share_id, **who, plates=plates, now=later(jobs)
    )


def test_open_shares_lists_areas_only(jobs):
    arjun = jobs.volunteer("u-arjun")
    out = open_shares(jobs.ports(), "O1", user_id="u-arjun", membership=arjun["membership"])
    assert out["available"] and out["trainingCompleted"] and out["capacityPlates"] == 40
    [row] = out["items"]
    assert row["platesUnclaimed"] == 150 and row["siteArea"] == "Area S1"
    assert row["pickupArea"] == "Connaught Place" and row["sensitive"] is True
    text = repr(row)
    assert "location" not in text.lower() and "shelter" not in text.lower()  # criterion 7


def test_unavailable_volunteer_sees_no_shares(jobs):
    v = jobs.volunteer("u-off", available=False)
    out = open_shares(jobs.ports(), "O1", user_id="u-off", membership=v["membership"])
    assert out == {**out, "available": False, "items": []}


def test_other_org_cannot_list(jobs):
    v = jobs.volunteer("u-x", org_id="O2")
    with pytest.raises(ServiceError) as e:
        open_shares(jobs.ports(), "O1", user_id="u-x", membership=v["membership"])
    assert e.value.status == 403


def test_claim_creates_assigned_job_and_lowers_unclaimed(jobs, events, audit_log):
    events()
    job = do_claim(jobs, jobs.volunteer("u-arjun"), 40)
    assert job["state"] == "ASSIGNED" and job["plates"] == 40  # criterion 2
    assert jobs.share(jobs.share_id)["platesUnclaimed"] == 110
    # criterion 7: the Job's Volunteer now sees the exact Site and pickup
    assert job["siteName"] == "Women's shelter Sector 3" and "siteLocation" in job
    assert float(job["pickupAddress"]["lat"]) == 28.6315
    assert [e["type"] for e in events()] == ["JobAssigned"]
    assert "JOB_ASSIGNED" in {a["action"] for a in audit_log()}  # criterion 18


def test_full_claim_drops_share_from_open_list(jobs):
    v = jobs.volunteer("u-big", plates=150)
    do_claim(jobs, v, 150)
    assert jobs.ports().store.open_shares("O1") == []
    assert "gsi4pk" not in jobs.share(jobs.share_id)


@pytest.mark.parametrize(
    ("left", "plates", "code"), [(50, 5, "VALIDATION_FAILED"), (8, 5, "VALIDATION_FAILED")]
)
def test_claim_limits(jobs, left, plates, code):
    jobs.w.put({**jobs.share(jobs.share_id), "platesUnclaimed": left})
    with pytest.raises(ServiceError) as e:
        do_claim(jobs, jobs.volunteer("u-a"), plates)
    assert (e.value.status, e.value.code) == (400, code)  # criterion 3


def test_last_eight_plates_claimed_exactly(jobs):
    jobs.w.put({**jobs.share(jobs.share_id), "platesUnclaimed": 8})
    assert do_claim(jobs, jobs.volunteer("u-a"), 8)["plates"] == 8


def test_claim_race_one_wins(jobs, monkeypatch):
    """Criterion 4: both read 30 left; the second write fails and re-reads 0 left."""
    jobs.w.put({**jobs.share(jobs.share_id), "platesUnclaimed": 30})
    a, b = jobs.volunteer("u-a"), jobs.volunteer("u-b")
    ports = jobs.ports()
    stale = ports.store.entity(jobs.share_id)
    real_entity = type(ports.store).entity
    calls = {"n": 0}

    def first_read_stale(self, entity_id):
        calls["n"] += 1
        return dict(stale) if calls["n"] == 1 else real_entity(self, entity_id)

    do_claim(jobs, a, 30)
    monkeypatch.setattr(type(ports.store), "entity", first_read_stale)
    with pytest.raises(ServiceError) as e:
        claim_share(ports, jobs.share_id, **b, plates=30, now=later(jobs))
    assert (e.value.status, e.value.code) == (409, "PLATES_ALREADY_CLAIMED")
    assert calls["n"] >= 2  # it retried after the conditional write failed
    assert jobs.share(jobs.share_id)["platesUnclaimed"] == 0


def test_untrained_volunteer_gets_403(jobs):
    v = jobs.volunteer("u-new", trained=False)
    with pytest.raises(ServiceError) as e:
        do_claim(jobs, v, 40)
    assert (e.value.status, e.value.code) == (403, "TRAINING_REQUIRED")  # criterion 5


def test_unavailable_volunteer_cannot_claim(jobs):
    with pytest.raises(ServiceError) as e:
        do_claim(jobs, jobs.volunteer("u-off", available=False), 40)
    assert e.value.code == "NOT_AVAILABLE"


def test_one_active_job_at_a_time(jobs):
    v = jobs.volunteer("u-a")
    do_claim(jobs, v, 40)
    with pytest.raises(ServiceError) as e:
        do_claim(jobs, v, 40)
    assert e.value.code == "ACTIVE_JOB_EXISTS"


def test_release_cancels_job_and_returns_plates(jobs, events, audit_log):
    v = jobs.volunteer("u-a")
    job = do_claim(jobs, v, 150)
    events()
    out = release_job(jobs.ports(), job["jobId"], **v, reason="Bike broke down", now=later(jobs, 9))
    assert out == {"jobId": job["jobId"], "state": "CANCELLED", "platesUnclaimed": 150}
    share = jobs.share(jobs.share_id)
    assert share["platesUnclaimed"] == 150 and share["gsi4pk"] == "ORG#O1#OPENSHARES"
    assert [e["type"] for e in events()] == ["JobReleased"]  # criterion 6
    assert "JOB_CANCELLED" in {a["action"] for a in audit_log()}
    with pytest.raises(ServiceError) as e:
        release_job(jobs.ports(), job["jobId"], **v, reason="again", now=later(jobs, 10))
    assert e.value.code == "INVALID_TRANSITION"  # terminal never reopens


def test_release_needs_reason_and_own_job(jobs):
    v = jobs.volunteer("u-a")
    job = do_claim(jobs, v, 40)
    with pytest.raises(ServiceError) as e:
        release_job(jobs.ports(), job["jobId"], **v, reason=" ", now=later(jobs))
    assert e.value.code == "REASON_REQUIRED"
    other = jobs.volunteer("u-b")
    with pytest.raises(ServiceError) as e:
        release_job(jobs.ports(), job["jobId"], **other, reason="x", now=later(jobs))
    assert e.value.status == 403


def test_job_view_hides_exact_site_from_others(jobs, put_membership):
    v = jobs.volunteer("u-a")
    job = do_claim(jobs, v, 40)
    from annasetu.domain.permissions import Membership

    donor = get_job(
        jobs.ports(),
        job["jobId"],
        user_id="u-donor",
        membership=Membership("DONOR", "d1", "ACTIVE"),
    )
    assert "siteLocation" not in donor and "siteName" not in donor and "pickupAddress" not in donor
    mine = my_jobs(jobs.ports(), user_id="u-a", membership=v["membership"])["items"]
    assert [j["jobId"] for j in mine] == [job["jobId"]] and "siteLocation" in mine[0]
