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


def test_start_trip_and_positions_over_rest(api, jobs):
    jobs.volunteer("u-arjun")
    _, job = api("POST", "/shares/{id}/claim", {"id": jobs.share_id}, {"plates": 40})
    status, body = api("POST", "/jobs/{id}/positions", {"id": job["jobId"]}, {"positions": []})
    assert (status, body["error"]["code"]) == (400, "VALIDATION_FAILED")
    status, out = api("POST", "/jobs/{id}/start-trip", {"id": job["jobId"]}, {})
    assert status == 200 and out["leg"] == "PICKUP"
    fix = {"lat": 28.6, "lng": 77.2, "at": "2026-12-18T11:35:00Z"}
    status, out = api("POST", "/jobs/{id}/positions", {"id": job["jobId"]}, {"positions": [fix]})
    assert status == 200 and out["accepted"] == 1
    status, view = api("GET", "/jobs/{id}/position", {"id": job["jobId"]})
    assert status == 200 and view["position"]["lat"] == 28.6


@pytest.mark.parametrize("kind", ["SPLIT_PROOF", "HANDOVER"])
def test_job_photo_upload_needs_only_uploads_lambda_env(
    rest_env, jobs, media_bucket, put_membership, api_event, monkeypatch, kind
):
    from annasetu.handlers.rest import uploads
    from annasetu.services.jobs import claim_share

    v = jobs.volunteer("u-arjun")
    job = claim_share(jobs.ports(), jobs.share_id, **v, plates=40, now=jobs.NOW)
    put_membership("u-arjun", "VOLUNTEER", "O1")
    # The Uploads Lambda only gets CORE_TABLE + MEDIA_BUCKET (infra api_stack).
    for name in ("AUDIT_TABLE", "EVENT_BUS_NAME", "EVENT_DLQ_URL"):
        monkeypatch.delenv(name, raising=False)
    body = {"kind": kind, "jobId": job["jobId"], "contentType": "image/jpeg"}
    event = api_event(
        "POST",
        resource="/uploads",
        body=body,
        sub="u-arjun",
        headers={"X-Active-Role": "VOLUNTEER:O1"},
    )
    res = uploads.handler(event, None)
    assert res["statusCode"] == 201
    assert json.loads(res["body"])["key"].startswith(f"jobs/{job['jobId']}/{kind}/")


@pytest.mark.parametrize("step", ["handover", "confirm-delivery", "discard", "site-outcome"])
def test_delivery_steps_are_routed(api, jobs, step):
    jobs.volunteer("u-arjun")
    _, job = api("POST", "/shares/{id}/claim", {"id": jobs.share_id}, {"plates": 40})
    status, body = api("POST", f"/jobs/{{id}}/{step}", {"id": job["jobId"]}, {"reason": "x"})
    assert status in (403, 409) and body["error"]["code"] != "NOT_FOUND"


def test_org_active_jobs_is_routed(api, jobs):
    status, body = api("GET", "/orgs/{orgId}/active-jobs", {"orgId": "O1"})
    assert (status, body["error"]["code"]) == (403, "WRONG_ROLE")  # Volunteer, not Org Admin
