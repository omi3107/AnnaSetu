"""Donor sign-up and terms (accounts-roles 03; criteria 3, 4, 5, 11)."""

import dataclasses
import json

import pytest

from annasetu.adapters import wiring
from annasetu.handlers.rest import donors

pytestmark = pytest.mark.usefixtures("rest_env")

ADDRESS = {"text": "12 Main Rd", "lat": 28.7, "lng": 77.1, "area": "Rohini", "city": "delhi"}


def form(**over):
    body = {
        "donorType": "CATERER",
        "businessName": "Sharma Caterers",
        "fssaiNumber": "12345678901234",
        "pickupAddress": ADDRESS,
        "termsVersion": "terms_v1",
    }
    return {**body, **over}


def call(api_event, method, resource, *, sub="u1", body=None, headers=None):
    event = api_event(method, sub=sub, body=body, headers=headers, resource=resource)
    res = donors.handler(event, None)
    return res["statusCode"], json.loads(res["body"] or "null")


def sign_up(api_event, **kw):
    return call(api_event, "POST", "/me/roles/donor", body=form(**kw))


def codes(body):
    return {(f["field"], f["code"]) for f in body["error"]["details"]["fields"]}


def test_sign_up_makes_active_donor(api_event, ddb, audit_table):
    status, body = sign_up(api_event)
    assert status == 201
    donor = body["donor"]
    assert donor["businessName"] == "Sharma Caterers"
    assert donor["termsVersion"] == "terms_v1" and donor["status"] == "ACTIVE"
    role = body["me"]["roles"][0]
    assert (role["role"], role["status"], role["scopeId"]) == (
        "DONOR",
        "ACTIVE",
        donor["donorId"],
    )
    assert body["me"]["lastActiveRole"] == f"DONOR:{donor['donorId']}"
    actions = {i["action"]["S"] for i in ddb.scan(TableName=audit_table)["Items"]}
    assert "DONOR_SIGNED_UP" in actions


def test_signed_up_donor_can_list_at_once(api_event, media_bucket):
    from annasetu.handlers.rest import listings

    _, body = sign_up(api_event)
    role = f"DONOR:{body['donor']['donorId']}"
    event = api_event(
        "POST", sub="u1", body={}, headers={"X-Active-Role": role}, resource="/listings"
    )
    assert listings.handler(event, None)["statusCode"] == 201


def test_second_sign_up_is_409(api_event):
    sign_up(api_event)
    status, body = sign_up(api_event)
    assert status == 409 and body["error"]["code"] == "ALREADY_DONOR"


@pytest.mark.parametrize(
    "over, expected",
    [
        ({"fssaiNumber": "32345678901234"}, ("fssaiNumber", "FSSAI_FORMAT_INVALID")),
        ({"fssaiNumber": None}, ("fssaiNumber", "FSSAI_REQUIRED")),
        (
            {"donorType": "FUNCTION_ORGANIZER", "fssaiNumber": None},
            ("licensedCaterer", "LICENSED_CATERER_REQUIRED"),
        ),
        ({"donorType": "HOUSEHOLD"}, ("donorType", "UNKNOWN_DONOR_TYPE")),
        ({"businessName": "  "}, ("businessName", "REQUIRED")),
        ({"pickupAddress": None}, ("pickupAddress", "REQUIRED")),
        ({"termsVersion": "terms_v0"}, ("termsVersion", "TERMS_NOT_CURRENT")),
    ],
)
def test_bad_sign_up_is_400(api_event, ddb, core_table, over, expected):
    status, body = sign_up(api_event, **over)
    assert status == 400 and body["error"]["code"] == "VALIDATION_FAILED"
    assert expected in codes(body)
    roles = ddb.scan(
        TableName=core_table,
        FilterExpression="begins_with(sk, :r)",
        ExpressionAttributeValues={":r": {"S": "ROLE#"}},
    )["Items"]
    assert roles == []


def test_religious_place_may_use_caterer(api_event):
    caterer = {"name": "Gupta Caterers", "fssaiNumber": "22345678901234"}
    status, body = sign_up(
        api_event, donorType="RELIGIOUS_PLACE", fssaiNumber=None, licensedCaterer=caterer
    )
    assert status == 201 and body["donor"]["licensedCaterer"] == caterer


def test_own_licence_drops_unused_caterer(api_event):
    caterer = {"name": "Gupta Caterers", "fssaiNumber": "22345678901234"}
    _, body = sign_up(api_event, licensedCaterer=caterer)
    assert "licensedCaterer" not in body["donor"]


def test_current_terms_has_version_and_text(api_event):
    event = api_event("GET", resource="/terms/current")
    event["queryStringParameters"] = {"lang": "hi"}
    res = donors.handler(event, None)
    body = json.loads(res["body"])
    assert res["statusCode"] == 200 and body["version"] == "terms_v1"
    assert list(body["text"]) == ["hi"]


def test_accept_new_terms(api_event, ddb, audit_table, monkeypatch):
    _, body = sign_up(api_event)
    role = {"X-Active-Role": f"DONOR:{body['donor']['donorId']}"}
    new = dataclasses.replace(wiring.terms(), version="terms_v2")
    monkeypatch.setattr(wiring, "terms", lambda: new)
    status, out = call(api_event, "POST", "/me/terms", body={"version": "terms_v1"}, headers=role)
    assert status == 400
    status, out = call(api_event, "POST", "/me/terms", body={"version": "terms_v2"}, headers=role)
    assert status == 200 and out == {"termsVersion": "terms_v2"}
    donor = wiring.account_store().donor(body["donor"]["donorId"])
    assert donor["termsVersion"] == "terms_v2"
    actions = [i["action"]["S"] for i in ddb.scan(TableName=audit_table)["Items"]]
    assert actions.count("TERMS_ACCEPTED") == 1


def test_accept_terms_needs_donor_role(api_event, put_membership):
    put_membership("u1", "VOLUNTEER", "o1")
    status, body = call(
        api_event,
        "POST",
        "/me/terms",
        body={"version": "terms_v1"},
        headers={"X-Active-Role": "VOLUNTEER:o1"},
    )
    assert status == 403 and body["error"]["code"] == "WRONG_ROLE"
