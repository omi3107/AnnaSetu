"""Invited-role onboarding and Volunteer settings (accounts-roles 04, 05; criteria 6, 7)."""

import json

import pytest

from annasetu.handlers.rest import roles

pytestmark = pytest.mark.usefixtures("rest_env")

ONBOARD = "/me/roles/{role}/{scopeId}/onboard"


def call(api_event, method, resource, *, body=None, role=None, path_params=None, sub="u1"):
    headers = {"X-Active-Role": role} if role else None
    event = api_event(
        method, sub=sub, body=body, headers=headers, resource=resource, path_params=path_params
    )
    res = roles.handler(event, None)
    return res["statusCode"], json.loads(res["body"] or "null")


def onboard(api_event, role, scope, body):
    return call(api_event, "POST", ONBOARD, body=body, path_params={"role": role, "scopeId": scope})


def actions(ddb, audit_table):
    return [i["action"]["S"] for i in ddb.scan(TableName=audit_table)["Items"]]


def test_invited_volunteer_becomes_active_with_profile(api_event, put_membership, ddb, audit_table):
    put_membership("u1", "VOLUNTEER", "o1", "INVITED")
    status, me = onboard(
        api_event, "VOLUNTEER", "o1", {"vehicle": "SCOOTER", "trainingCompleted": True}
    )
    assert status == 200
    assert me["roles"] == [
        {
            "role": "VOLUNTEER",
            "scopeId": "o1",
            "status": "ACTIVE",
            "onboardedAt": me["roles"][0]["onboardedAt"],
        }
    ]
    assert me["lastActiveRole"] == "VOLUNTEER:o1"
    status, vol = call(api_event, "GET", "/volunteers/me", role="VOLUNTEER:o1")
    assert status == 200 and vol["capacityPlates"] == 40  # prefilled by vehicle
    assert vol["available"] is False and vol["trainingCompletedAt"]
    assert "ROLE_ONBOARDED" in actions(ddb, audit_table)


def test_onboard_twice_is_409(api_event, put_membership):
    put_membership("u1", "VOLUNTEER", "o1", "INVITED")
    onboard(api_event, "VOLUNTEER", "o1", {"vehicle": "CAR"})
    status, body = onboard(api_event, "VOLUNTEER", "o1", {"vehicle": "CAR"})
    assert status == 409 and body["error"]["code"] == "ALREADY_ONBOARDED"


def test_onboard_without_invite_is_403(api_event):
    status, body = onboard(api_event, "VOLUNTEER", "o9", {"vehicle": "CAR"})
    assert status == 403 and body["error"]["code"] == "ROLE_NOT_HELD"


@pytest.mark.parametrize(
    "body, field",
    [({"vehicle": "BUS"}, "vehicle"), ({"vehicle": "CAR", "capacityPlates": 0}, "capacityPlates")],
)
def test_bad_volunteer_details_are_400_and_stay_invited(api_event, put_membership, body, field):
    put_membership("u1", "VOLUNTEER", "o1", "INVITED")
    status, out = onboard(api_event, "VOLUNTEER", "o1", body)
    assert status == 400 and out["error"]["details"]["fields"][0]["field"] == field
    status, _ = call(api_event, "GET", "/volunteers/me", role="VOLUNTEER:o1")
    assert status == 403  # still INVITED


def test_site_incharge_onboard_needs_name(api_event, put_membership):
    put_membership("u1", "SITE_INCHARGE", "s1", "INVITED")
    status, out = onboard(api_event, "SITE_INCHARGE", "s1", {})
    assert status == 400
    status, me = onboard(
        api_event, "SITE_INCHARGE", "s1", {"name": "Asha", "phone": "+91 98100 00000"}
    )
    assert status == 200 and me["name"] == "Asha" and me["phone"] == "+919810000000"
    assert me["roles"][0]["status"] == "ACTIVE"


def test_donor_role_cannot_be_onboarded_here(api_event, put_membership):
    put_membership("u1", "DONOR", "d1", "INVITED")
    assert onboard(api_event, "DONOR", "d1", {})[0] == 400


@pytest.fixture
def volunteer(api_event, put_membership):
    put_membership("u1", "VOLUNTEER", "o1", "INVITED")
    onboard(api_event, "VOLUNTEER", "o1", {"vehicle": "SCOOTER"})


def test_availability_sets_sparse_index(api_event, volunteer, ddb, core_table):
    status, vol = call(
        api_event, "PATCH", "/volunteers/me", body={"available": True}, role="VOLUNTEER:o1"
    )
    assert status == 200 and vol["available"] is True
    item = ddb.get_item(TableName=core_table, Key={"pk": {"S": "ORG#o1"}, "sk": {"S": "VOL#u1"}})[
        "Item"
    ]
    assert item["gsi5pk"]["S"] == "ORG#o1#AVAILABLE"
    call(api_event, "PATCH", "/volunteers/me", body={"available": False}, role="VOLUNTEER:o1")
    item = ddb.get_item(TableName=core_table, Key={"pk": {"S": "ORG#o1"}, "sk": {"S": "VOL#u1"}})[
        "Item"
    ]
    assert "gsi5pk" not in item


def test_vehicle_change_prefills_plates_and_bad_fields_400(api_event, volunteer):
    _, vol = call(
        api_event, "PATCH", "/volunteers/me", body={"vehicle": "CAR"}, role="VOLUNTEER:o1"
    )
    assert vol["capacityPlates"] == 150
    _, vol = call(
        api_event, "PATCH", "/volunteers/me", body={"capacityPlates": 90}, role="VOLUNTEER:o1"
    )
    assert vol["vehicle"] == "CAR" and vol["capacityPlates"] == 90
    for body in ({"capacityPlates": -1}, {"available": "yes"}, {"orgId": "o2"}):
        assert call(api_event, "PATCH", "/volunteers/me", body=body, role="VOLUNTEER:o1")[0] == 400


def test_training_complete_once(api_event, volunteer, ddb, audit_table):
    for _ in range(2):
        status, vol = call(
            api_event, "POST", "/volunteers/me/training-complete", role="VOLUNTEER:o1"
        )
        assert status == 200 and vol["trainingCompletedAt"]
    assert actions(ddb, audit_table).count("TRAINING_COMPLETED") == 1


def test_volunteer_routes_need_volunteer_role(api_event, put_membership):
    put_membership("u1", "DONOR", "d1")
    status, body = call(api_event, "GET", "/volunteers/me", role="DONOR:d1")
    assert status == 403 and body["error"]["code"] == "WRONG_ROLE"
