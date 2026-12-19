"""Org Admin active Jobs map (jobs-tracking 10; D27, D92)."""

from datetime import timedelta

import pytest

from annasetu.domain.permissions import Membership
from annasetu.services.errors import ServiceError
from annasetu.services.jobs import (
    claim_share,
    org_active_jobs,
    post_positions,
    release_job,
    start_trip,
)

ADMIN = {"user_id": "u-farah", "membership": Membership("ORG_ADMIN", "O1", "ACTIVE")}


def at(jobs, minutes):
    return jobs.NOW + timedelta(minutes=minutes)


@pytest.fixture
def two_jobs(jobs):
    a, b = jobs.volunteer("u-a", plates=100), jobs.volunteer("u-b", plates=50)
    ja = claim_share(jobs.ports(), jobs.share_id, **a, plates=100, now=at(jobs, 2))["jobId"]
    jb = claim_share(jobs.ports(), jobs.share_id, **b, plates=50, now=at(jobs, 2))["jobId"]
    start_trip(jobs.ports(), ja, **a, now=at(jobs, 3))
    fix = {"lat": 28.6, "lng": 77.21, "at": at(jobs, 4).isoformat()}
    post_positions(
        jobs.ports(),
        ja,
        user_id="u-a",
        membership=a["membership"],
        body={"positions": [fix]},
        now=at(jobs, 4),
    )
    return {"a": (ja, a), "b": (jb, b)}


def test_org_admin_sees_own_sites_and_active_jobs_with_positions(jobs, two_jobs):
    ja, _ = two_jobs["a"]
    out = org_active_jobs(jobs.ports(), "O1", **ADMIN, now=at(jobs, 4))
    assert [s["siteId"] for s in out["sites"]] == ["S1"]
    assert out["sites"][0]["location"]  # own Sites, exact (D27)
    by_id = {j["jobId"]: j for j in out["items"]}
    assert set(by_id) == {two_jobs["a"][0], two_jobs["b"][0]}
    a = by_id[ja]
    assert (
        a["leg"] == "PICKUP" and float(a["position"]["lat"]) == 28.6 and not a["position"]["stale"]
    )
    assert "pickupAddress" not in a  # Volunteer's own view only


def test_stale_position_is_flagged(jobs, two_jobs):
    out = org_active_jobs(jobs.ports(), "O1", **ADMIN, now=at(jobs, 10))
    a = next(j for j in out["items"] if j["jobId"] == two_jobs["a"][0])
    assert a["position"]["stale"] is True  # "last seen"


def test_ended_jobs_drop_off_the_map(jobs, two_jobs):
    jb, b = two_jobs["b"]
    release_job(jobs.ports(), jb, **b, reason="Rain", now=at(jobs, 5))
    out = org_active_jobs(jobs.ports(), "O1", **ADMIN, now=at(jobs, 5))
    assert [j["jobId"] for j in out["items"]] == [two_jobs["a"][0]]


def test_other_org_and_other_roles_are_refused(jobs, two_jobs):
    other = {"user_id": "u-x", "membership": Membership("ORG_ADMIN", "O2", "ACTIVE")}
    with pytest.raises(ServiceError) as e:
        org_active_jobs(jobs.ports(), "O1", **other, now=at(jobs, 4))
    assert e.value.status == 403
    _, vol = two_jobs["a"]
    with pytest.raises(ServiceError) as e:
        org_active_jobs(
            jobs.ports(), "O1", user_id="u-a", membership=vol["membership"], now=at(jobs, 4)
        )
    assert e.value.status == 403
