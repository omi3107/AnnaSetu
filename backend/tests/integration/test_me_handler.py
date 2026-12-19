"""GET/PATCH /me (accounts-roles criteria 1, 12; api.md §2)."""

import json

import pytest

from annasetu.handlers.rest import me

pytestmark = pytest.mark.usefixtures("rest_env")


def call(event):
    res = me.handler(event, None)
    return res["statusCode"], json.loads(res["body"] or "null")


def audit_actions(ddb, audit_table):
    return sorted(i["action"]["S"] for i in ddb.scan(TableName=audit_table)["Items"])


def test_new_email_creates_account_with_no_roles(ddb, audit_table, api_event):
    status, body = call(api_event("GET", sub="new1", email="new@x.in"))
    assert status == 200
    assert body["userId"] == "new1" and body["email"] == "new@x.in"
    assert body["roles"] == []
    assert body["preferredLanguage"] == "en"
    assert body["notificationPrefs"] == {"email": True, "push": True}
    # Second call reads, does not create again.
    assert call(api_event("GET", sub="new1"))[0] == 200
    assert audit_actions(ddb, audit_table) == ["USER_CREATED"]


def test_lists_held_roles_not_removed(put_membership, api_event):
    put_membership("u1", "ORG_ADMIN", "o1")
    put_membership("u1", "VOLUNTEER", "o1", "INVITED")
    put_membership("u1", "DONOR", "d1", "REMOVED")
    _, body = call(api_event("GET"))
    assert {(r["role"], r["status"]) for r in body["roles"]} == {
        ("ORG_ADMIN", "ACTIVE"),
        ("VOLUNTEER", "INVITED"),
    }


def test_patch_profile_and_language(ddb, audit_table, api_event):
    call(api_event("GET"))
    status, body = call(
        api_event(
            "PATCH",
            body={"name": " Sunita ", "phone": "+91 98100 00000", "preferredLanguage": "hi"},
        )
    )
    assert status == 200
    assert (body["name"], body["phone"], body["preferredLanguage"]) == (
        "Sunita",
        "+919810000000",
        "hi",
    )
    assert "PROFILE_UPDATED" in audit_actions(ddb, audit_table)
    entry = next(
        i for i in ddb.scan(TableName=audit_table)["Items"] if i["action"]["S"] == "PROFILE_UPDATED"
    )
    assert "Sunita" not in json.dumps(entry)  # no personal data in the Audit Log


def test_last_active_role_must_be_held(put_membership, api_event):
    put_membership("u1", "SITE_INCHARGE", "s1")
    call(api_event("GET"))
    status, body = call(api_event("PATCH", body={"lastActiveRole": "SITE_INCHARGE:s1"}))
    assert (status, body["lastActiveRole"]) == (200, "SITE_INCHARGE:s1")
    status, body = call(api_event("PATCH", body={"lastActiveRole": "DONOR:d9"}))
    assert status == 400
    assert body["error"]["details"]["fields"] == [
        {"field": "lastActiveRole", "code": "ROLE_NOT_HELD"}
    ]


@pytest.mark.parametrize(
    ("patch", "field", "code"),
    [
        ({"name": ""}, "name", "OUT_OF_RANGE"),
        ({"phone": "12ab"}, "phone", "PHONE_INVALID"),
        ({"preferredLanguage": "fr"}, "preferredLanguage", "UNKNOWN_LANGUAGE"),
        ({"email": "x@y.in"}, "email", "NOT_EDITABLE"),
    ],
)
def test_patch_validation(patch, field, code, api_event):
    call(api_event("GET"))
    status, body = call(api_event("PATCH", body=patch))
    assert status == 400
    assert body["error"]["code"] == "VALIDATION_FAILED"
    assert body["error"]["details"]["fields"] == [{"field": field, "code": code}]


def test_bad_json_and_no_claims(api_event):
    call(api_event("GET"))
    assert call({**api_event("PATCH"), "body": "{nope"})[0] == 400
    status, body = call(api_event("GET", sub=None))
    assert (status, body["error"]["code"]) == (401, "UNAUTHENTICATED")


def test_cors_header_on_errors(api_event):
    res = me.handler(api_event("GET", sub=None), None)
    assert res["headers"]["Access-Control-Allow-Origin"] == "*"


PREFS = "/me/notification-prefs"


def test_put_notification_prefs(ddb, audit_table, api_event):
    """Notifications criterion 7: prefs saved; the Notifier reads them (test_notifier)."""
    call(api_event("GET"))
    status, body = call(api_event("PUT", resource=PREFS, body={"email": False, "push": True}))
    assert status == 200
    assert body["notificationPrefs"] == {"email": False, "push": True}
    assert call(api_event("GET"))[1]["notificationPrefs"] == {"email": False, "push": True}
    assert "NOTIFICATION_PREFS_UPDATED" in audit_actions(ddb, audit_table)


@pytest.mark.parametrize(
    "body",
    [{"email": False}, {"email": "no", "push": True}, {"email": True, "push": True, "sms": True}],
)
def test_notification_prefs_validation(body, api_event):
    call(api_event("GET"))
    status, err = call(api_event("PUT", resource=PREFS, body=body))
    assert status == 400 and err["error"]["code"] == "VALIDATION_FAILED"
