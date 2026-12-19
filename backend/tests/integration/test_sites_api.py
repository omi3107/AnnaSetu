"""Site home, Headcount, Pause Offers and Site settings (site-ops 02; D92; criteria 6, 8–10)."""

import json

import pytest

from annasetu.adapters.dynamo_codec import from_item
from annasetu.handlers.events import matching as matching_events
from annasetu.handlers.rest import sites

SITE_ROUTE = "/sites/{siteId}"
HC_ROUTE = "/sites/{siteId}/headcount/{date}/{mealServiceId}"
PAUSE_ROUTE = "/sites/{siteId}/pause"
INCHARGE = ("u-s1", "SITE_INCHARGE", "S1")
ADMIN = ("u-farah", "ORG_ADMIN", "O1")


@pytest.fixture
def frozen(monkeypatch, world):
    t = {"now": world.NOW}  # 18 Dec 17:00 IST
    monkeypatch.setattr(sites, "utc_now", lambda: t["now"])
    monkeypatch.setattr(matching_events, "utc_now", lambda: t["now"])
    return t


@pytest.fixture
def call(rest_env, frozen, api_event, put_membership):
    def _call(method, resource, body=None, who=INCHARGE, **params):
        sub, role, scope = who
        put_membership(sub, role, scope)
        event = api_event(
            method,
            resource=resource,
            path_params={"siteId": "S1", **params},
            body=body,
            sub=sub,
            headers={"X-Active-Role": f"{role}:{scope}"},
        )
        res = sites.handler(event, None)
        return res["statusCode"], json.loads(res["body"] or "null")

    return _call


def audit(ddb, audit_table):
    rows = ddb.query(
        TableName=audit_table,
        KeyConditionExpression="pk = :p",
        ExpressionAttributeValues={":p": {"S": "SITE#S1"}},
    )["Items"]
    return [from_item(r) for r in rows]


def event_types(drain, domain_bus):
    return [b["detail-type"] for b in drain(domain_bus["capture_url"])]


def test_site_home_shows_headcount_and_need(world, call):
    world.site("S1", headcount=80, received=30)
    status, body = call("GET", SITE_ROUTE)
    assert status == 200
    (dinner,) = body["today"]
    assert dinner["date"] == "2026-12-18" and dinner["current"] and not dinner["inProgress"]
    assert (dinner["headcount"], dinner["need"], dinner["estimated"]) == (80, 50, False)  # crit. 3
    assert body["paused"] is False and body["pendingOffers"] == 0


def test_missing_headcount_is_estimated_and_offers_yesterday(world, call):
    world.site("S1", headcount=None, capacity=100)
    world.put({"pk": "SITE#S1", "sk": "HC#2026-12-17#ms-dinner", "headcount": 64, "version": 1})
    _, body = call("GET", SITE_ROUTE)
    (dinner,) = body["today"]
    assert (dinner["headcount"], dinner["need"], dinner["estimated"]) == (None, 70, True)
    assert dinner["yesterdayHeadcount"] == 64  # "Same as yesterday (64)"


def test_site_incharge_sets_headcount(world, call, ddb, audit_table, drain, domain_bus):
    world.site("S1", headcount=None)
    drain(domain_bus["capture_url"])
    status, body = call(
        "PUT", HC_ROUTE, {"headcount": 90}, date="2026-12-18", mealServiceId="ms-dinner"
    )
    assert status == 200
    assert body["today"][0]["headcount"] == 90 and body["today"][0]["need"] == 90
    (entry,) = audit(ddb, audit_table)
    assert entry["action"] == "HEADCOUNT_SET" and entry["toState"] == "90"
    assert "evidence" not in entry
    assert event_types(drain, domain_bus) == ["HeadcountSet"]
    # changed during the evening (story 5)
    _, body = call(
        "PUT", HC_ROUTE, {"headcount": 120}, date="2026-12-18", mealServiceId="ms-dinner"
    )
    assert body["today"][0]["headcount"] == 120


def test_org_admin_sets_headcount_on_behalf_of_site(world, call, ddb, audit_table):
    world.site("S1", headcount=40, received=10)
    status, body = call(
        "PUT", HC_ROUTE, {"headcount": 70}, who=ADMIN, date="2026-12-18", mealServiceId="ms-dinner"
    )
    assert status == 200 and body["today"][0]["need"] == 60
    (entry,) = audit(ddb, audit_table)  # criterion 9
    assert entry["evidence"] == {"onBehalfOfSite": "S1"} and entry["fromState"] == "40"
    assert entry["actorRole"] == "ORG_ADMIN:O1"


@pytest.mark.parametrize(
    ("body", "params", "status", "code"),
    [
        ({"headcount": -1}, {}, 400, "VALIDATION_FAILED"),
        ({"headcount": "80"}, {}, 400, "VALIDATION_FAILED"),
        ({"headcount": 80}, {"date": "2026-12-30"}, 400, "VALIDATION_FAILED"),
        ({"headcount": 80}, {"date": "18-12-2026"}, 400, "VALIDATION_FAILED"),
        ({"headcount": 80}, {"mealServiceId": "ms-lunch"}, 404, "NOT_FOUND"),
    ],
)
def test_bad_headcount_requests(world, call, body, params, status, code):
    world.site("S1")
    path = {"date": "2026-12-18", "mealServiceId": "ms-dinner", **params}
    got, out = call("PUT", HC_ROUTE, body, **path)
    assert (got, out["error"]["code"]) == (status, code)


def test_other_sites_and_orgs_are_refused(world, call):
    world.site("S1")
    for who in (("u-x", "SITE_INCHARGE", "S2"), ("u-y", "ORG_ADMIN", "O2")):
        status, body = call("GET", SITE_ROUTE, who=who)
        assert (status, body["error"]["code"]) == (403, "NOT_YOURS")
    status, _ = call("POST", PAUSE_ROUTE, {"paused": True}, who=("u-v", "VOLUNTEER", "O1"))
    assert status == 403


def test_pause_until_next_meal_service_day_then_resume(
    world, call, ddb, audit_table, drain, domain_bus
):
    world.site("S1", 80)
    drain(domain_bus["capture_url"])
    status, body = call("POST", PAUSE_ROUTE, {"paused": True, "reason": "Kitchen full"})
    assert status == 200 and body["paused"] is True
    # current Meal Service day is 17 Dec (its Dinner ended 01:00) → resumes at Dinner of 18 Dec
    assert body["offersPausedUntil"] == "2026-12-18T13:30:00.000Z"
    assert body["pauseReason"] == "Kitchen full"
    status, body = call("POST", PAUSE_ROUTE, {"paused": False})
    assert status == 200 and body["paused"] is False and body["offersPausedUntil"] is None
    actions = [e["action"] for e in audit(ddb, audit_table)]
    assert sorted(actions) == ["SITE_PAUSED", "SITE_RESUMED"]
    assert sorted(event_types(drain, domain_bus)) == ["SitePaused", "SiteResumed"]


def test_paused_site_gets_no_offer(world, call, frozen):
    """criterion 6: matching skips a paused Site until the pause ends."""
    world.site("S1", 80)
    world.site("S2", 80, km=4.0)
    world.listing(60)
    frozen["now"] = world.NOW.replace(hour=20)  # Dinner in progress
    call("POST", PAUSE_ROUTE, {"paused": True})
    out = matching_events.handler(
        {"detail": {"eventId": "evt-p", "type": "ListingConfirmed", "listingId": world.LISTING}},
        None,
    )
    assert out == {"outcome": "OFFERED"}
    assert [s["siteId"] for s in world.shares()] == ["S2"]


def test_site_incharge_sets_storage_but_not_sensitive(world, call):
    world.site("S1")
    status, body = call("PATCH", SITE_ROUTE, {"storagePlates": 40})
    assert status == 200 and body["storagePlates"] == 40
    status, body = call("PATCH", SITE_ROUTE, {"sensitive": True})  # criterion 8
    assert (status, body["error"]["code"]) == (403, "FIELD_NOT_ALLOWED")
    assert body["error"]["details"]["fields"] == ["sensitive"]


def test_org_admin_edits_settings_and_address_stays_out_of_audit(world, call, ddb, audit_table):
    world.site("S1")
    change = {
        "sensitive": True,
        "diets": ["VEG"],
        "canReheat": False,
        "exactAddress": "Gali 4, Seelampur",
        "location": {"lat": 28.67, "lng": 77.27},
        "mealServices": [
            {"mealServiceId": "ms-dinner", "name": "Dinner", "start": "19:00", "end": "01:00"},
            {"name": "Lunch", "start": "12:00", "end": "15:00"},
        ],
    }
    status, body = call("PATCH", SITE_ROUTE, change, who=ADMIN)
    assert status == 200
    assert body["sensitive"] is True and body["diets"] == ["VEG"]
    assert body["exactAddress"] == "Gali 4, Seelampur"
    assert [m["name"] for m in body["today"]] == ["Lunch", "Dinner"]
    (entry,) = audit(ddb, audit_table)
    assert entry["action"] == "SITE_SETTINGS_CHANGED"
    assert "exactAddress" in entry["snapshot"]["fields"]
    assert "exactAddress" not in entry["snapshot"]["after"]
    assert entry["evidence"] == {"onBehalfOfSite": "S1"}


@pytest.mark.parametrize(
    ("services", "code"),
    [
        (  # criterion 10
            [
                {"name": "Lunch", "start": "12:00", "end": "15:00"},
                {"name": "Late lunch", "start": "14:00", "end": "16:00"},
            ],
            "MEAL_SERVICES_OVERLAP",
        ),
        ([{"name": "Dinner", "start": "19:00", "end": "19:00"}], "MEAL_SERVICES_INVALID"),
        ([{"name": "Dinner", "start": "7pm", "end": "22:00"}], "MEAL_SERVICES_INVALID"),
    ],
)
def test_invalid_meal_services_are_400(world, call, services, code):
    world.site("S1")
    status, body = call("PATCH", SITE_ROUTE, {"mealServices": services}, who=ADMIN)
    assert (status, body["error"]["code"]) == (400, "VALIDATION_FAILED")
    assert body["error"]["details"]["fields"] == [{"field": "mealServices", "code": code}]


def test_unknown_or_empty_settings_are_400(world, call):
    world.site("S1")
    status, body = call("PATCH", SITE_ROUTE, {"capacity": 500}, who=ADMIN)
    assert status == 400 and body["error"]["details"]["fields"][0]["code"] == "UNKNOWN_FIELD"
    status, _ = call("PATCH", SITE_ROUTE, {}, who=ADMIN)
    assert status == 400
