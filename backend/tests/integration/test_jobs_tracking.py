"""Start trip and Live Tracking (jobs-tracking 04; criteria 8, 9, 17, 18; D27, D87, D89)."""

from datetime import timedelta

import pytest

from annasetu.domain.permissions import Membership
from annasetu.services.errors import ServiceError
from annasetu.services.jobs import (
    claim_share,
    get_position,
    listing_jobs,
    post_positions,
    site_jobs,
    start_trip,
)

DONOR = {"user_id": "u-donor", "membership": Membership("DONOR", "d1", "ACTIVE")}
SITE = {"user_id": "u-S1", "membership": Membership("SITE_INCHARGE", "S1", "ACTIVE")}
ORG = {"user_id": "u-farah", "membership": Membership("ORG_ADMIN", "O1", "ACTIVE")}


def at(jobs, minutes):
    return jobs.NOW + timedelta(minutes=minutes)


def fix(jobs, minutes, lat=28.60, lng=77.21):
    return {"lat": lat, "lng": lng, "accuracyM": 8, "at": at(jobs, minutes).isoformat()}


@pytest.fixture
def job(jobs):
    v = jobs.volunteer("u-arjun")
    j = claim_share(jobs.ports(), jobs.share_id, **v, plates=40, now=at(jobs, 3))
    j["who"] = v
    return j


def post(jobs, job, minutes, **body):
    who = {k: job["who"][k] for k in ("user_id", "membership")}
    body.setdefault("positions", [fix(jobs, minutes)])
    return post_positions(jobs.ports(), job["jobId"], **who, body=body, now=at(jobs, minutes))


def picked_up(jobs, job):
    item = jobs.ports().store.job(job["jobId"])
    jobs.w.put({**item, "state": "PICKED_UP", "gsi2sk": "JOB#PICKED_UP#x"})


def test_positions_rejected_before_start_trip(jobs, job):
    with pytest.raises(ServiceError) as e:
        post(jobs, job, 4)
    assert (e.value.status, e.value.code) == (409, "TRACKING_OFF")  # criterion 8


def test_start_trip_then_positions_reach_tracker(jobs, job, events, audit_log):
    events()
    out = start_trip(jobs.ports(), job["jobId"], **job["who"], now=at(jobs, 4))
    assert out["tripStartedAt"] and out["leg"] == "PICKUP"
    assert [e["type"] for e in events()] == ["TripStarted"]
    assert "TRIP_STARTED" in {a["action"] for a in audit_log()}  # criterion 18
    res = post(jobs, job, 5)
    assert res["accepted"] == 1 and res["leg"] == "PICKUP" and res["expectedArrival"]
    [p] = jobs.tracker.devices[f"JOB#{job['jobId']}"]
    assert (p.lat, p.lng) == (28.60, 77.21)
    stored = jobs.ports().store.job(job["jobId"])
    assert float(stored["lastPosition"]["lat"]) == 28.60


def test_only_the_jobs_volunteer_posts(jobs, job):
    start_trip(jobs.ports(), job["jobId"], **job["who"], now=at(jobs, 4))
    other = jobs.volunteer("u-other")
    with pytest.raises(ServiceError) as e:
        post_positions(
            jobs.ports(),
            job["jobId"],
            user_id="u-other",
            membership=other["membership"],
            body={"positions": [fix(jobs, 5)]},
            now=at(jobs, 5),
        )
    assert e.value.status == 403


def test_positions_rejected_after_hand_over(jobs, job):
    item = jobs.ports().store.job(job["jobId"])
    jobs.w.put({**item, "state": "HANDED_OVER", "tripStartedAt": "x"})
    with pytest.raises(ServiceError) as e:
        post(jobs, job, 30)
    assert e.value.code == "TRACKING_OFF"  # criterion 8


@pytest.mark.parametrize(
    "bad", [[], [{"lat": 200, "lng": 1, "at": "2026-12-18T12:00:00Z"}], [{"lat": 1}]]
)
def test_bad_positions(jobs, job, bad):
    start_trip(jobs.ports(), job["jobId"], **job["who"], now=at(jobs, 4))
    with pytest.raises(ServiceError) as e:
        post(jobs, job, 5, positions=bad)
    assert e.value.code == "VALIDATION_FAILED"


def test_pickup_leg_visible_to_donor_not_site(jobs, job):
    """Criterion 9 (D27 matrix)."""
    start_trip(jobs.ports(), job["jobId"], **job["who"], now=at(jobs, 4))
    post(jobs, job, 5)
    p = jobs.ports()
    assert "position" in get_position(p, job["jobId"], **DONOR, now=at(jobs, 5))
    assert "position" not in get_position(p, job["jobId"], **SITE, now=at(jobs, 5))
    assert "position" in get_position(p, job["jobId"], **ORG, now=at(jobs, 5))


def test_delivery_leg_visible_to_site_not_donor(jobs, job):
    start_trip(jobs.ports(), job["jobId"], **job["who"], now=at(jobs, 4))
    picked_up(jobs, job)
    post(jobs, job, 20)
    p = jobs.ports()
    assert "position" not in get_position(p, job["jobId"], **DONOR, now=at(jobs, 20))
    site_view = get_position(p, job["jobId"], **SITE, now=at(jobs, 20))
    assert site_view["position"]["stale"] is False and site_view["leg"] == "DELIVERY"
    assert "siteLocation" not in site_view and "pickupAddress" not in site_view  # D27
    assert get_position(p, job["jobId"], **SITE, now=at(jobs, 22))["position"]["stale"] is True


def test_other_site_and_donor_cannot_read(jobs, job):
    with pytest.raises(ServiceError):
        get_position(
            jobs.ports(),
            job["jobId"],
            user_id="u-x",
            membership=Membership("SITE_INCHARGE", "S9", "ACTIVE"),
            now=at(jobs, 5),
        )
    with pytest.raises(ServiceError):
        get_position(
            jobs.ports(),
            job["jobId"],
            user_id="u-y",
            membership=Membership("DONOR", "d9", "ACTIVE"),
            now=at(jobs, 5),
        )


def test_simulated_flag_shows_and_uses_same_checks(jobs, job):
    """Criterion 17: same endpoint, same checks; the view says Simulated."""
    with pytest.raises(ServiceError):
        post(jobs, job, 4, simulated=True)
    start_trip(jobs.ports(), job["jobId"], **job["who"], now=at(jobs, 4))
    post(jobs, job, 5, simulated=True)
    assert get_position(jobs.ports(), job["jobId"], **DONOR, now=at(jobs, 5))["simulated"] is True


def test_arrival_recomputed_at_most_every_2_min(jobs, job):
    start_trip(jobs.ports(), job["jobId"], **job["who"], now=at(jobs, 4))
    first = post(jobs, job, 5)["expectedArrival"]
    far = {"positions": [fix(jobs, 6, lat=28.40)]}
    assert post(jobs, job, 6, **far)["expectedArrival"] == first  # 1 min later: kept
    assert post(jobs, job, 7, **far)["expectedArrival"] != first  # 2 min: recomputed


def test_arrival_caution_sent_once(jobs, job, events, audit_log):
    start_trip(jobs.ports(), job["jobId"], **job["who"], now=at(jobs, 4))
    meta = jobs.w.meta()
    jobs.w.put(
        {**meta, "pk": f"LST#{jobs.LISTING}", "sk": "META", "safeUntil": at(jobs, 40).isoformat()}
    )
    events()
    post(jobs, job, 5, positions=[fix(jobs, 5, lat=28.30)])  # far away: arrives too late
    post(jobs, job, 8, positions=[fix(jobs, 8, lat=28.30)])
    types = [e["type"] for e in events()]
    assert types.count("JobArrivalCaution") == 1
    assert "ARRIVAL_CAUTION" in {a["action"] for a in audit_log()}
    assert get_position(jobs.ports(), job["jobId"], **DONOR, now=at(jobs, 8))["arrivalCaution"]


def test_donor_and_site_lists(jobs, job):
    start_trip(jobs.ports(), job["jobId"], **job["who"], now=at(jobs, 4))
    post(jobs, job, 5)
    p = jobs.ports()
    [d] = listing_jobs(p, jobs.LISTING, **DONOR, now=at(jobs, 5))["items"]
    assert d["jobId"] == job["jobId"] and "position" in d
    [s] = site_jobs(p, "S1", **SITE, now=at(jobs, 5))["items"]
    assert s["jobId"] == job["jobId"] and "position" not in s


def test_position_tells_watching_screens_ids_only(jobs, job):
    """Live tracking (jobs-tracking 10): each position push names the Listing and Job only."""
    from dataclasses import replace

    start_trip(jobs.ports(), job["jobId"], **job["who"], now=at(jobs, 4))
    pushed = []
    ports = replace(jobs.ports(), live=lambda subject, type_, data: pushed.append((type_, data)))
    who = {k: job["who"][k] for k in ("user_id", "membership")}
    post_positions(ports, job["jobId"], **who, body={"positions": [fix(jobs, 5)]}, now=at(jobs, 5))
    assert {t for t, _ in pushed} == {"listing.changed", "job.changed"}
    assert all(set(d) <= {"event", "listingId", "jobId"} for _, d in pushed)
    assert "28.6" not in repr(pushed)
