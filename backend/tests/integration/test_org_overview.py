"""Org Admin overview (site-ops 05; D27, D92; criterion 12)."""

import json
from datetime import timedelta

import pytest

from annasetu.handlers.rest import sites as sites_rest
from annasetu.services.jobs import claim_share

ROUTE = "/orgs/{orgId}/overview"


@pytest.fixture(autouse=True)
def fresh_cache():
    sites_rest._OVERVIEW_CACHE.clear()
    yield
    sites_rest._OVERVIEW_CACHE.clear()


@pytest.fixture
def call(rest_env, api_event, put_membership, monkeypatch, jobs):
    monkeypatch.setattr(sites_rest, "utc_now", lambda: jobs.NOW + timedelta(minutes=5))

    def _call(org="O1", who=("u-farah", "ORG_ADMIN", "O1")):
        sub, role, scope = who
        put_membership(sub, role, scope)
        event = api_event(
            "GET",
            resource=ROUTE,
            path_params={"orgId": org},
            sub=sub,
            headers={"X-Active-Role": f"{role}:{scope}"},
        )
        res = sites_rest.handler(event, None)
        return res["statusCode"], json.loads(res["body"])

    return _call


@pytest.fixture
def org(jobs, world):
    """O1: S1 (Job on the way) and S2 (no Headcount, an Offer waiting); O2: S9."""
    vol = jobs.volunteer("u-a", plates=150)
    claim_share(jobs.ports(), jobs.share_id, **vol, plates=150, now=jobs.NOW + timedelta(minutes=1))
    jobs.volunteer("u-b")
    jobs.volunteer("u-c", available=False)
    world.site("S2", headcount=None, name="Shahdara Site 2")
    world.put(
        {
            "pk": "LST#L9",
            "sk": "SHARE#SH9",
            "shareId": "SH9",
            "siteId": "S2",
            "state": "OFFERED",
            "gsi2pk": "SITE#S2",
            "gsi2sk": "SHARE#OFFERED#2026-12-18T11:00:00Z",
        }
    )
    world.org("O2")
    world.site("S9", 50, org_id="O2")
    jobs.volunteer("u-z", org_id="O2")
    world.put(
        {
            "pk": "USER#u-farah",
            "sk": "NOTIF#2026-12-18T11:00:00Z#N1",
            "notificationId": "N1",
            "type": "DECISION",
            "role": "ORG_ADMIN",
            "scopeId": "O1",
            "at": "2026-12-18T11:00:00Z",
            "actionNeeded": False,
            "ttl": 4_102_444_800,
        }
    )


def test_overview_shows_own_sites_volunteers_jobs_and_feed(call, org):
    status, body = call()
    assert status == 200
    by_id = {s["siteId"]: s for s in body["sites"]}
    assert set(by_id) == {"S1", "S2"}  # criterion 12: no S9
    s1, s2 = by_id["S1"], by_id["S2"]
    assert s1["next"]["headcount"] == 150 and s1["paused"] is False
    assert s2["next"]["estimated"] is True and s2["pendingOffers"] == 1
    assert s2["gaps"] == {"missingHeadcount": True, "unansweredOffers": True}
    status_of = {v["userId"]: v["status"] for v in body["volunteers"]}
    assert status_of == {"u-a": "ON_JOB", "u-b": "AVAILABLE", "u-c": "OFF"}  # no u-z
    assert body["activeJobs"] == 1
    assert [n["notificationId"] for n in body["feed"]] == ["N1"]


def test_other_org_and_roles_are_refused(call, org):
    status, body = call(org="O2")
    assert (status, body["error"]["code"]) == (403, "NOT_YOURS")
    status, _ = call(who=("u-s1", "SITE_INCHARGE", "S1"))
    assert status == 403


def test_org_part_is_cached_for_15_seconds(call, org, world):
    call()
    world.site("S3", 10, name="New Site")
    _, body = call()
    assert "S3" not in {s["siteId"] for s in body["sites"]}  # served from cache
    sites_rest._OVERVIEW_CACHE["O1"] = (0.0, sites_rest._OVERVIEW_CACHE["O1"][1])  # expire
    _, body = call()
    assert "S3" in {s["siteId"] for s in body["sites"]}
