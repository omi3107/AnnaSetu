"""Listings REST routes end to end: moto DynamoDB + S3, fake clock Scheduler.

Covers speak-to-list 02 (create / edit draft, uploads, expiry) and the food-safety
route boxes (preview Verdict on PATCH, confirm 422 problems, label access).
"""

import json
from datetime import UTC, datetime, timedelta

import boto3
import pytest

from annasetu.adapters import wiring
from annasetu.handlers.rest import listings as listings_handler
from annasetu.handlers.rest import uploads as uploads_handler

ADDRESS = {"text": "12 Main Rd", "lat": 28.6, "lng": 77.2, "area": "Rohini", "city": "Delhi"}
DONOR = "DONOR:d1"
ADDRESS_ITEM = {
    "M": {
        "text": {"S": ADDRESS["text"]},
        "lat": {"N": "28.6"},
        "lng": {"N": "77.2"},
        "area": {"S": "Rohini"},
        "city": {"S": "Delhi"},
    }
}


class FakeScheduler:
    def __init__(self):
        self.calls = []

    def schedule(self, listing_id, alerts, safe_until):
        self.calls.append(listing_id)
        return [f"clock-{listing_id}-{a.kind}" for a in alerts]

    def cancel(self, listing_id):
        pass


@pytest.fixture
def env(rest_env, media_bucket, ddb, core_table, put_membership, monkeypatch):
    scheduler = FakeScheduler()
    monkeypatch.setattr(wiring, "clock_scheduler", lambda: scheduler)
    put_membership("u1", "DONOR", "d1")
    put_membership("u2", "DONOR", "d2")
    put_membership("u3", "VOLUNTEER", "o1")
    for donor_id, donor_type, extra in (
        ("d1", "RESTAURANT_HOTEL", {"fssaiNumber": {"S": "12345678901234"}}),
        ("d2", "FUNCTION_ORGANIZER", {}),
    ):
        ddb.put_item(
            TableName=core_table,
            Item={
                "pk": {"S": f"DONOR#{donor_id}"},
                "sk": {"S": "PROFILE"},
                "donorId": {"S": donor_id},
                "donorType": {"S": donor_type},
                "businessName": {"S": "Sharma Caterers"},
                "status": {"S": "ACTIVE"},
                "pickupAddress": ADDRESS_ITEM,
                "termsVersion": {"S": "terms_v1"},
                **extra,
            },
        )
    return scheduler


def call(handler, api_event, method, resource, *, sub="u1", role=DONOR, body=None, **kw):
    headers = {"X-Active-Role": role, **kw.pop("headers", {})}
    event = api_event(method, sub=sub, body=body, headers=headers, resource=resource, **kw)
    res = handler.handler(event, None)
    return res["statusCode"], json.loads(res["body"])


def create(api_event, **kw):
    return call(listings_handler, api_event, "POST", "/listings", **kw)


def patch(api_event, listing_id, body, **kw):
    return call(
        listings_handler,
        api_event,
        "PATCH",
        "/listings/{id}",
        body=body,
        path_params={"id": listing_id},
        **kw,
    )


def upload_photo(api_event, listing_id, size=1000):
    status, out = call(
        uploads_handler,
        api_event,
        "POST",
        "/uploads",
        body={"kind": "PHOTO", "listingId": listing_id, "contentType": "image/jpeg"},
    )
    assert status == 201
    boto3.client("s3").put_object(Bucket="media-test", Key=out["key"], Body=b"x" * size)
    return out


def ready_listing(api_event):
    _, listing = create(api_event)
    lid = listing["listingId"]
    photo = upload_photo(api_event, lid)
    cooked = (datetime.now(UTC) - timedelta(minutes=30)).isoformat()
    status, out = patch(
        api_event,
        lid,
        {
            "photoKeys": [photo["key"]],
            "plates": 40,
            "cookedAt": cooked,
            "holdingState": "HOT",
            "servedOrDisplayed": False,
            "dishes": [{"name": "Dal makhani", "foodCategories": ["DAL"], "diet": "VEG"}],
        },
    )
    assert status == 200, out
    return lid, out


# --- Create ---


def test_create_draft_prefills_address_and_expires_in_24h(env, api_event):
    status, listing = create(api_event)
    assert status == 201
    assert listing["state"] == "DRAFT"
    assert listing["pickupAddress"]["area"] == "Rohini"
    assert listing["photoKeys"] == [] and listing["dishes"] == []
    expires = datetime.fromisoformat(listing["expiresAt"])
    assert timedelta(hours=23, minutes=59) < expires - datetime.now(UTC) <= timedelta(hours=24)
    window = listing["pickupWindow"]
    start, end = (datetime.fromisoformat(window[k]) for k in ("start", "end"))
    assert end - start == timedelta(minutes=60)


def test_create_with_same_idempotency_key_returns_first_draft(env, api_event):
    _, first = create(api_event, headers={"Idempotency-Key": "k-1"})
    status, again = create(api_event, headers={"Idempotency-Key": "k-1"})
    assert status == 201 and again["listingId"] == first["listingId"]


def test_only_a_donor_can_create(env, api_event):
    status, body = create(api_event, sub="u3", role="VOLUNTEER:o1")
    assert status == 403 and body["error"]["code"] == "ONBOARDING_REQUIRED"


def test_role_not_held_is_403(env, api_event):
    status, body = create(api_event, role="DONOR:d2")
    assert status == 403 and body["error"]["code"] == "ROLE_NOT_HELD"


# --- Edit ---


def test_patch_saves_fields_as_donor_and_returns_preview_and_problems(env, api_event):
    _, listing = create(api_event)
    status, out = patch(api_event, listing["listingId"], {"plates": 40, "holdingState": "HOT"})
    assert status == 200, out
    saved = out["listing"]
    assert saved["plates"] == 40
    assert saved["fieldSources"] == {"plates": "DONOR", "holdingState": "DONOR"}
    assert out["preview"] is None  # no Dish yet
    codes = {p["code"] for p in out["problems"]}
    assert codes == {"PHOTO_REQUIRED", "DISH_REQUIRED"}


def test_patch_writes_no_audit_entry(env, api_event, ddb, audit_table):
    _, listing = create(api_event)
    before = ddb.scan(TableName=audit_table)["Count"]
    patch(api_event, listing["listingId"], {"plates": 10})
    assert ddb.scan(TableName=audit_table)["Count"] == before


def test_patch_replaces_dishes_and_keeps_known_ids(env, api_event):
    _, listing = create(api_event)
    lid = listing["listingId"]
    _, out = patch(api_event, lid, {"dishes": [{"name": "Rice"}, {"name": "Dal"}]})
    rice = next(d for d in out["listing"]["dishes"] if d["name"] == "Rice")
    status, out = patch(api_event, lid, {"dishes": [{**rice, "name": "Jeera rice"}]})
    assert status == 200, out
    assert [(d["dishId"], d["name"]) for d in out["listing"]["dishes"]] == [
        (rice["dishId"], "Jeera rice")
    ]


def test_patch_null_clears_a_field(env, api_event):
    _, listing = create(api_event)
    lid = listing["listingId"]
    patch(api_event, lid, {"plates": 10})
    _, out = patch(api_event, lid, {"plates": None})
    assert "plates" not in out["listing"]


@pytest.mark.parametrize(
    ("body", "field", "code"),
    [
        ({"state": "OPEN"}, "state", "NOT_EDITABLE"),
        ({"plates": 0}, "plates", "OUT_OF_RANGE"),
        ({"holdingState": "WARM"}, "holdingState", "UNKNOWN_VALUE"),
        ({"cookedAt": "2099-01-01T00:00:00+00:00"}, "cookedAt", "IN_FUTURE"),
        ({"pickupAddress": {"text": "x"}}, "pickupAddress", "REQUIRED"),
        (
            {"dishes": [{"name": "Dal", "foodCategories": ["X"]}]},
            "dishes[0].foodCategories",
            "UNKNOWN_VALUE",
        ),
        ({"photoKeys": ["photos/other/a.jpg"]}, "photoKeys[0]", "NOT_YOURS"),
    ],
)
def test_patch_rejects_bad_fields(env, api_event, body, field, code):
    _, listing = create(api_event)
    status, out = patch(api_event, listing["listingId"], body)
    assert status == 400
    assert {"field": field, "code": code} in out["error"]["details"]["fields"]


def test_photo_must_be_uploaded_and_small(env, api_event):
    _, listing = create(api_event)
    lid = listing["listingId"]
    missing = f"photos/{lid}/nothing.jpg"
    _, out = patch(api_event, lid, {"photoKeys": [missing]})
    assert out["error"]["details"]["fields"] == [
        {"field": "photoKeys[0]", "code": "UPLOAD_MISSING"}
    ]
    big = upload_photo(api_event, lid, size=5 * 1024 * 1024 + 1)
    _, out = patch(api_event, lid, {"photoKeys": [big["key"]]})
    assert out["error"]["details"]["fields"] == [{"field": "photoKeys[0]", "code": "TOO_LARGE"}]


def test_other_donor_cannot_edit(env, api_event):
    _, listing = create(api_event)
    status, out = patch(api_event, listing["listingId"], {"plates": 5}, sub="u2", role="DONOR:d2")
    assert status == 403 and out["error"]["code"] == "NOT_YOURS"


def test_expired_draft_is_404_draft_expired(env, api_event, ddb, core_table):
    _, listing = create(api_event)
    lid = listing["listingId"]
    ddb.update_item(
        TableName=core_table,
        Key={"pk": {"S": f"LST#{lid}"}, "sk": {"S": "META"}},
        UpdateExpression="SET #t = :t",
        ExpressionAttributeNames={"#t": "ttl"},
        ExpressionAttributeValues={":t": {"N": str(int(datetime.now(UTC).timestamp()) - 1)}},
    )
    status, out = call(
        listings_handler, api_event, "GET", "/listings/{id}", path_params={"id": lid}
    )
    assert status == 404 and out["error"]["code"] == "DRAFT_EXPIRED"


# --- Uploads ---


def test_upload_returns_presigned_put_for_a_photo_key(env, api_event):
    _, listing = create(api_event)
    out = upload_photo(api_event, listing["listingId"])
    assert out["key"].startswith(f"photos/{listing['listingId']}/") and out["key"].endswith(".jpg")
    assert "media-test" in out["url"]


def test_upload_rejects_other_kinds(env, api_event):
    _, listing = create(api_event)
    status, out = call(
        uploads_handler,
        api_event,
        "POST",
        "/uploads",
        body={"kind": "PHOTO", "listingId": listing["listingId"], "contentType": "image/gif"},
    )
    assert status == 400 and out["error"]["details"]["fields"][0]["field"] == "contentType"


# --- Confirm and label ---


def confirm(api_event, lid, body=None, **kw):
    return call(
        listings_handler,
        api_event,
        "POST",
        "/listings/{id}/confirm",
        body=body or {"decision": "ACCEPT"},
        path_params={"id": lid},
        **kw,
    )


def test_confirm_with_problems_is_422_with_fields(env, api_event):
    _, listing = create(api_event)
    status, out = confirm(api_event, listing["listingId"])
    assert status == 422
    codes = {f["code"] for f in out["error"]["details"]["fields"]}
    assert {"PHOTO_REQUIRED", "DISH_REQUIRED", "PLATES_REQUIRED"} <= codes


def test_function_organizer_needs_a_caterer_licence(env, api_event):
    _, listing = create(api_event, sub="u2", role="DONOR:d2")
    status, out = confirm(api_event, listing["listingId"], sub="u2", role="DONOR:d2")
    assert status == 422
    assert {"field": "catererLicence", "code": "LICENSED_CATERER_REQUIRED"} in out["error"][
        "details"
    ]["fields"]


def test_confirm_ready_draft_opens_it_and_drops_ttl(env, api_event, ddb, core_table):
    lid, _ = ready_listing(api_event)
    status, out = confirm(api_event, lid)
    assert status == 200, out
    assert out["state"] == "OPEN"
    assert env.calls == [lid]
    meta = ddb.get_item(TableName=core_table, Key={"pk": {"S": f"LST#{lid}"}, "sk": {"S": "META"}})[
        "Item"
    ]
    assert "ttl" not in meta


def test_label_for_the_donor_with_business_name(env, api_event):
    lid, _ = ready_listing(api_event)
    confirm(api_event, lid)
    status, label = call(
        listings_handler, api_event, "GET", "/listings/{id}/label", path_params={"id": lid}
    )
    assert status == 200, label
    assert label["source"] == {"name": "Sharma Caterers", "area": "Rohini"}


def test_label_denied_to_people_not_on_the_listing(env, api_event):
    lid, _ = ready_listing(api_event)
    confirm(api_event, lid)
    status, out = call(
        listings_handler,
        api_event,
        "GET",
        "/listings/{id}/label",
        sub="u3",
        role="VOLUNTEER:o1",
        path_params={"id": lid},
    )
    assert status == 403 and out["error"]["code"] == "NOT_YOURS"


def test_confirm_reject_without_reason_is_400_and_draft_stays(env, api_event):
    lid, _ = ready_listing(api_event)
    status, out = confirm(api_event, lid, {"decision": "REJECT"})
    assert status == 400 and out["error"]["code"] == "REASON_REQUIRED"
    _, again = call(listings_handler, api_event, "GET", "/listings/{id}", path_params={"id": lid})
    assert again["listing"]["state"] == "DRAFT"


def test_repeat_confirm_with_same_key_returns_first_result(env, api_event, ddb, audit_table):
    lid, _ = ready_listing(api_event)
    key = {"Idempotency-Key": "c-1"}
    status, first = confirm(api_event, lid, headers=key)
    assert status == 200
    entries = ddb.scan(TableName=audit_table)["Count"]
    status, again = confirm(api_event, lid, headers=key)
    assert status == 200
    assert again["state"] == "OPEN" and again["verdict"] == first["verdict"]
    assert again["safeUntil"] == first["safeUntil"]
    assert ddb.scan(TableName=audit_table)["Count"] == entries  # nothing recorded twice
    assert env.calls == [lid]


def test_repeat_confirm_with_a_new_key_is_409(env, api_event):
    lid, _ = ready_listing(api_event)
    confirm(api_event, lid, headers={"Idempotency-Key": "c-1"})
    status, out = confirm(api_event, lid, headers={"Idempotency-Key": "c-2"})
    assert status == 409 and out["error"]["code"] == "INVALID_TRANSITION"


def test_confirm_needs_current_terms(env, api_event, ddb, core_table):
    lid, _ = ready_listing(api_event)
    ddb.update_item(
        TableName=core_table,
        Key={"pk": {"S": "DONOR#d1"}, "sk": {"S": "PROFILE"}},
        UpdateExpression="SET termsVersion = :v",
        ExpressionAttributeValues={":v": {"S": "terms_v0"}},
    )
    status, body = confirm(api_event, lid)
    assert status == 403 and body["error"]["code"] == "TERMS_UPDATE_REQUIRED"
