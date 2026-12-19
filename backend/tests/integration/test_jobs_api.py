"""Jobs REST routes (jobs-tracking 02, api.md §7)."""

import json
from datetime import timedelta

import pytest

from annasetu.handlers.rest import jobs as jobs_api


@pytest.fixture
def api(rest_env, jobs, monkeypatch, api_event, put_membership):
    monkeypatch.setattr(jobs_api, "utc_now", lambda: jobs.NOW + timedelta(minutes=5))

    def call(method, resource, path_params=None, body=None, sub="u-arjun"):
        put_membership(sub, "VOLUNTEER", "O1")
        event = api_event(
            method,
            resource=resource,
            path_params=path_params,
            body=body,
            sub=sub,
            headers={"X-Active-Role": "VOLUNTEER:O1"},
        )
        res = jobs_api.handler(event, None)
        return res["statusCode"], json.loads(res["body"] or "null")

    return call


def test_claim_then_view_then_release_over_rest(api, jobs):
    jobs.volunteer("u-arjun")
    status, body = api("GET", "/orgs/{orgId}/open-shares", {"orgId": "O1"})
    assert status == 200 and body["items"][0]["platesUnclaimed"] == 150
    status, job = api("POST", "/shares/{id}/claim", {"id": jobs.share_id}, {"plates": 40})
    assert status == 200 and job["state"] == "ASSIGNED" and "siteLocation" in job
    status, mine = api("GET", "/volunteers/me/jobs")
    assert status == 200 and mine["items"][0]["jobId"] == job["jobId"]
    status, out = api("POST", "/jobs/{id}/release", {"id": job["jobId"]}, {"reason": "Rain"})
    assert status == 200 and out["state"] == "CANCELLED"


def test_claim_errors_map_to_http(api, jobs):
    jobs.volunteer("u-arjun", trained=False)
    status, body = api("POST", "/shares/{id}/claim", {"id": jobs.share_id}, {"plates": 40})
    assert (status, body["error"]["code"]) == (403, "TRAINING_REQUIRED")
    jobs.volunteer("u-arjun")
    status, body = api("POST", "/shares/{id}/claim", {"id": jobs.share_id}, {"plates": 5})
    assert (status, body["error"]["code"]) == (400, "VALIDATION_FAILED")
    status, body = api("POST", "/shares/{id}/claim", {"id": jobs.share_id}, {"plates": 400})
    assert (status, body["error"]["code"]) == (409, "PLATES_ALREADY_CLAIMED")
