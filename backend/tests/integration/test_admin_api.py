"""Platform Admin lists and status changes; suspended Donor (accounts-roles 06; criterion 10)."""

import json

import pytest

from annasetu.handlers.rest import admin, listings, me

pytestmark = pytest.mark.usefixtures("rest_env")

ADMIN = "PLATFORM_ADMIN"


@pytest.fixture
def seeded(ddb, core_table, put_membership):
    put_membership("a1", "PLATFORM_ADMIN")
    put_membership("u1", "DONOR", "d1")
    put_membership("u2", "ORG_ADMIN", "o1")
    rows = [
        ("DONOR#d1", {"donorId": "d1", "businessName": "Sharma", "status": "ACTIVE"}),
        ("DONOR#d2", {"donorId": "d2", "businessName": "Gupta", "status": "SUSPENDED"}),
        ("ORG#o1", {"orgId": "o1", "name": "Asha Trust", "verificationStatus": "VERIFIED"}),
        ("ORG#o2", {"orgId": "o2", "name": "New NGO", "verificationStatus": "PENDING"}),
    ]
    for pk, fields in rows:
        item = {"pk": {"S": pk}, "sk": {"S": "PROFILE"}, "version": {"N": "1"}}
        item |= {k: {"S": v} for k, v in fields.items()}
        ddb.put_item(TableName=core_table, Item=item)


def call(handler, api_event, method, resource, *, sub="a1", role=ADMIN, body=None, **kw):
    params = kw.pop("query", None)
    event = api_event(
        method, sub=sub, body=body, headers={"X-Active-Role": role}, resource=resource, **kw
    )
    event["queryStringParameters"] = params
    res = handler.handler(event, None)
    return res["statusCode"], json.loads(res["body"] or "null")


def status_change(api_event, kind, entity_id, body, **kw):
    return call(
        admin,
        api_event,
        "POST",
        f"/admin/{kind}/{{id}}/status",
        body=body,
        path_params={"id": entity_id},
        **kw,
    )


def test_lists_by_status(api_event, seeded):
    _, out = call(admin, api_event, "GET", "/admin/donors", query={"status": "SUSPENDED"})
    assert [r["donorId"] for r in out["items"]] == ["d2"]
    _, out = call(admin, api_event, "GET", "/admin/orgs")
    assert {r["orgId"]: r["status"] for r in out["items"]} == {"o1": "VERIFIED", "o2": "PENDING"}
    assert call(admin, api_event, "GET", "/admin/orgs", query={"status": "NOPE"})[0] == 400


def test_only_platform_admin(api_event, seeded):
    status, body = call(admin, api_event, "GET", "/admin/donors", sub="u2", role="ORG_ADMIN:o1")
    assert status == 403 and body["error"]["code"] == "WRONG_ROLE"


def test_suspend_needs_reason_and_is_audited(api_event, seeded, ddb, audit_table):
    status, body = status_change(api_event, "donors", "d1", {"status": "SUSPENDED"})
    assert status == 400 and body["error"]["details"]["fields"][0]["code"] == "REASON_REQUIRED"
    status, row = status_change(
        api_event, "donors", "d1", {"status": "SUSPENDED", "reason": "Spoiled food twice"}
    )
    assert status == 200 and row["status"] == "SUSPENDED"
    entry = next(
        i
        for i in ddb.scan(TableName=audit_table)["Items"]
        if i["action"]["S"] == "DONOR_STATUS_CHANGED"
    )
    assert entry["reason"]["S"] == "Spoiled food twice"


def test_verify_org_and_unknown_id(api_event, seeded):
    assert status_change(api_event, "orgs", "o1", {"status": "PENDING"})[0] == 400
    status, row = status_change(api_event, "orgs", "o2", {"status": "VERIFIED"})
    assert status == 200 and row["status"] == "VERIFIED" and row["statusReason"] is None
    assert status_change(api_event, "orgs", "o9", {"status": "VERIFIED"})[0] == 404


def test_suspended_donor_cannot_list_and_sees_reason(api_event, seeded):
    status_change(api_event, "donors", "d1", {"status": "SUSPENDED", "reason": "Spoiled food"})
    status, body = call(
        listings, api_event, "POST", "/listings", sub="u1", role="DONOR:d1", body={}
    )
    assert status == 403 and body["error"]["code"] == "SUSPENDED"
    res = me.handler(api_event("GET", sub="u1"), None)
    role = json.loads(res["body"])["roles"][0]
    assert role["suspended"] is True and role["statusReason"] == "Spoiled food"


def test_reactivated_donor_lists_again(api_event, seeded, media_bucket):
    status_change(api_event, "donors", "d1", {"status": "SUSPENDED", "reason": "x"})
    status_change(api_event, "donors", "d1", {"status": "ACTIVE"})
    res = me.handler(api_event("GET", sub="u1"), None)
    assert "suspended" not in json.loads(res["body"])["roles"][0]


def test_suspended_org_shows_on_site_incharge_role(
    api_event, seeded, ddb, core_table, put_membership
):
    put_membership("u3", "SITE_INCHARGE", "s1")
    ddb.put_item(
        TableName=core_table,
        Item={
            "pk": {"S": "ORG#o1"},
            "sk": {"S": "SITE#s1"},
            "orgId": {"S": "o1"},
            "gsi7pk": {"S": "ENTITY#s1"},
            "gsi7sk": {"S": "META"},
        },
    )
    status_change(api_event, "orgs", "o1", {"status": "SUSPENDED", "reason": "Audit pending"})
    res = me.handler(api_event("GET", sub="u3"), None)
    role = json.loads(res["body"])["roles"][0]
    assert role["suspended"] is True and role["statusReason"] == "Audit pending"


def test_unknown_admin_route_is_404(api_event, seeded):
    assert call(admin, api_event, "GET", "/admin/sites")[0] == 404
