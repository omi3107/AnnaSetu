"""Impact aggregator, public views, journey + hide (impact-dashboard 02–05;
criteria 1–8)."""

import json

import pytest

from annasetu.handlers.events import impact_aggregator
from annasetu.handlers.rest import impact as impact_rest
from annasetu.handlers.rest import public_impact

L = "01JLISTINGMATCH00000000000"
AT = "2026-12-18T15:00:00+00:00"  # 20:30 IST


@pytest.fixture
def stats_table(ddb, monkeypatch):
    ddb.create_table(
        TableName="stats",
        KeySchema=[
            {"AttributeName": "pk", "KeyType": "HASH"},
            {"AttributeName": "sk", "KeyType": "RANGE"},
        ],
        AttributeDefinitions=[
            {"AttributeName": "pk", "AttributeType": "S"},
            {"AttributeName": "sk", "AttributeType": "S"},
        ],
        BillingMode="PAY_PER_REQUEST",
    )
    monkeypatch.setenv("STATS_TABLE", "stats")
    public_impact._CACHE.clear()
    return "stats"


@pytest.fixture
def impact_world(rest_env, stats_table, media_bucket, world):
    world.site("S1", 100, area="Regharpura, Karol Bagh")
    world.listing(100, originalQuantity={"value": 40, "unit": "kg"})
    world.put(
        {
            "pk": f"LST#{L}",
            "sk": "JOB#J1",
            "jobId": "J1",
            "listingId": L,
            "shareId": "SH1",
            "siteId": "S1",
            "orgId": "O1",
            "volunteerId": "V1",
            "state": "DELIVERED",
            "plates": 40,
            "platesDelivered": 40,
            "deliveredAt": AT,
            "mealServiceId": "ms-dinner",
            "mealServiceDate": "2026-12-18",
            "gsi7pk": "ENTITY#J1",
            "gsi7sk": "META",
            "version": 3,
        }
    )
    return world


def send(type_, data, *, event_id="e1", entity="J1", at=AT):
    detail = {
        "eventId": event_id,
        "type": type_,
        "at": at,
        "listingId": L,
        "entityId": entity,
        "data": data,
    }
    return impact_aggregator.handler({"detail": detail}, None)["outcome"]


def row(ddb, scope, period="DAY#2026-12-18"):
    from annasetu.adapters.dynamo_codec import from_item
    from annasetu.adapters.stats_store import _plain

    item = ddb.get_item(TableName="stats", Key={"pk": {"S": scope}, "sk": {"S": period}})
    return _plain(from_item(item["Item"])) if "Item" in item else {}


DELIVERED = {"siteId": "S1", "orgId": "O1", "plates": 40, "mealServiceId": "ms-dinner"}


def test_delivery_counts_meals_and_estimated_kg_in_each_scope(impact_world, ddb):
    assert send("JobDelivered", {**DELIVERED, "mealServiceDate": "2026-12-18"}) == "APPLIED"
    city = row(ddb, "CITY#delhi")
    assert city["mealsServed"] == 40 and city["estimatedKg"] == 16  # criterion 2
    assert city["platesOutcomeNotRecorded"] == 40
    for scope in ("AREA#karol-bagh", "SITE#S1", "DONOR#d1", "ORG#O1", "VOL#V1"):
        assert row(ddb, scope)["mealsServed"] == 40, scope
    assert row(ddb, "MEAL#S1#ms-dinner")["mealsServed"] == 40
    assert row(ddb, "CITY#delhi", "TOTAL")["mealsServed"] == 40


def test_same_event_twice_counts_once(impact_world, ddb):
    """Criterion 8."""
    assert send("JobDelivered", DELIVERED) == "APPLIED"
    assert send("JobDelivered", DELIVERED) == "DUPLICATE"
    assert row(ddb, "CITY#delhi")["mealsServed"] == 40


def test_handover_is_ignored(impact_world, ddb):
    """Criterion 1."""
    assert send("JobHandedOver", DELIVERED) == "IGNORED"
    assert row(ddb, "CITY#delhi") == {}


def test_outcome_and_listing_and_decision_events(impact_world, ddb):
    send("ListingConfirmed", {"plates": 100, "verdict": "SAFE"}, event_id="e0", entity=L)
    send("JobDelivered", DELIVERED)
    out = {"platesServed": 30, "platesDiscarded": 10, "reason": "Spilled", "siteId": "S1"}
    send("SiteOutcomeRecorded", out, event_id="e2", at="2026-12-19T04:00:00+00:00")
    reject = {"entity": "JOB", "step": "PICKUP", "decision": "REJECT", "reason": "Cold"}
    send("DecisionMade", reject, event_id="e3")
    city = row(ddb, "CITY#delhi")
    assert city["platesListed"] == 100 and city["verdictCounts.safe"] == 1
    assert city["platesServed"] == 30 and city["platesOutcomeNotRecorded"] == 0
    assert city["rejectionsByReason.PICKUP:cold"] == 1
    assert row(ddb, "AREA#connaught-place")["platesListed"] == 100  # pickup area


def get(path, params=None, view=None):
    resource = "/public/impact/views/{view}" if view else "/public/impact"
    event = {
        "httpMethod": "GET",
        "resource": resource,
        "path": path,
        "queryStringParameters": params,
        "pathParameters": {"view": view} if view else None,
        "requestContext": {},
    }
    res = public_impact.handler(event, None)
    return res["statusCode"], json.loads(res["body"]), res["headers"]


def test_public_tiles_without_sign_in(impact_world, ddb, monkeypatch):
    from datetime import datetime

    from annasetu.domain.meal_service import IST
    from annasetu.services import impact

    monkeypatch.setattr(public_impact, "utc_now", lambda: datetime(2026, 12, 18, 22, tzinfo=IST))
    send("JobDelivered", DELIVERED)
    status, body, headers = get("/public/impact", {"city": "delhi", "period": "today"})
    assert status == 200
    assert body["tiles"] == {"mealsServed": 40, "estimatedKg": 16, "pctWithinSafeTime": 100}
    assert body["period"] == "TODAY" and body["from"] == "2026-12-18"
    assert headers["Cache-Control"] == "public, max-age=30"  # + Lambda cache = 60 s (crit. 7)
    assert "verdictCounts" not in json.dumps(body)
    assert set(body) == {"city", "period", "from", "to", "tiles", "updatedAt"}
    assert impact.AGGREGATED_EVENTS


def test_public_tiles_cached_for_a_minute(impact_world, ddb, monkeypatch):
    from datetime import datetime

    from annasetu.domain.meal_service import IST

    monkeypatch.setattr(public_impact, "utc_now", lambda: datetime(2026, 12, 18, 22, tzinfo=IST))
    clock = [1000.0]
    real = public_impact.cached
    monkeypatch.setattr(
        public_impact, "cached", lambda k, t, b: real(k, t, b, clock=lambda: clock[0])
    )
    assert get("/public/impact", {"period": "today"})[1]["tiles"]["mealsServed"] == 0
    send("JobDelivered", DELIVERED)
    assert get("/public/impact", {"period": "today"})[1]["tiles"]["mealsServed"] == 0
    clock[0] += 61
    assert get("/public/impact", {"period": "today"})[1]["tiles"]["mealsServed"] == 40


def test_public_rejects_unknown_period_and_city(impact_world):
    assert get("/public/impact", {"period": "year"})[0] == 400
    assert get("/public/impact", {"city": "mumbai"})[0] == 404


@pytest.fixture
def at_demo(monkeypatch):
    from datetime import datetime

    from annasetu.domain.meal_service import IST

    monkeypatch.setattr(public_impact, "utc_now", lambda: datetime(2026, 12, 18, 22, tzinfo=IST))


def test_hunger_gap_per_area_and_meal_service(impact_world, at_demo):
    impact_world.site("S2", None, area="Dwarka Sector 3", capacity=100, received=35)
    impact_world.site("S3", 50, area="Nowhere", received=10)  # unknown area: left out
    impact_world.put(
        {"pk": "SITE#S1", "sk": "HC#2026-12-18#ms-dinner", "headcount": 100, "platesReceived": 40}
    )
    status, body, _ = get("/x", {"period": "today"}, view="hunger-gap")
    assert status == 200
    rows = [
        (r["areaId"], r["mealService"], r["headcount"], r["fed"], r["pctFed"]) for r in body["rows"]
    ]
    assert rows == [("dwarka", "Dinner", 70, 35, 50), ("karol-bagh", "Dinner", 100, 40, 40)]


def test_funnel_shows_not_recorded_separately(impact_world, ddb, at_demo):
    """Criterion 3."""
    send("ListingConfirmed", {"plates": 100, "verdict": "SAFE"}, event_id="e0", entity=L)
    send("JobDelivered", DELIVERED)
    status, body, _ = get("/x", {"period": "today"}, view="funnel")
    assert body["funnel"] == {
        "listed": 100,
        "delivered": 40,
        "served": 0,
        "notRecorded": 40,
        "discarded": 0,
    }


def test_festive_calendar_covers_the_winter_day_by_day(impact_world, at_demo):
    send("JobDelivered", DELIVERED)
    status, body, _ = get("/x", {"period": "today"}, view="festive-calendar")
    assert body["from"] == "2026-11-01" and body["to"] == "2026-12-18"
    assert len(body["days"]) == 48
    assert body["days"][-1] == {"date": "2026-12-18", "mealsServed": 40}
    assert body["days"][0]["mealsServed"] == 0


def test_unknown_view_is_404(impact_world, at_demo):
    assert get("/x", None, view="leaderboard")[0] == 404


def test_live_map_returns_area_hotspots_only(impact_world, at_demo):
    """Criterion 4: area centres (jittered ≤ 300 m) and counts; no Site or Volunteer data."""
    send("JobDelivered", DELIVERED)
    status, body, _ = get("/x", {"period": "today"}, view="live-map")
    assert status == 200
    [spot] = body["hotspots"]
    assert set(spot) == {"areaId", "areaName", "lat", "lng", "radiusMeters", "mealsServed"}
    assert spot["areaId"] == "karol-bagh" and spot["mealsServed"] == 40
    assert abs(spot["lat"] - 28.6519) < 0.003 and abs(spot["lng"] - 77.1909) < 0.004
    text = json.dumps(body)
    for secret in ("S1", "V1", "volunteer", "Regharpura", "location"):
        assert secret not in text


# --- journey of a meal (impact-dashboard 05) ---


@pytest.fixture
def journeys(impact_world, at_demo):
    impact_world.put(
        {
            "pk": "DONOR#d1",
            "sk": "PROFILE",
            "donorId": "d1",
            "donorType": "CATERER",
            "businessName": "Sharma Caterers",
        }
    )
    impact_world.put(
        {
            **impact_world.meta(),
            "confirmedAt": "2026-12-18T13:00:00+00:00",
            "cookedAt": "2026-12-18T12:00:00+00:00",
            "photoKeys": ["photos/food.jpg"],
            "pickupAddress": {"text": "Sector 7", "lat": 28.63, "lng": 77.21, "area": "Rohini"},
        }
    )
    return impact_world


def journey():
    public_impact._CACHE.clear()
    return get("/x", None, view="meal-journey")[1]["journey"]


def test_journey_is_public_safe_and_runs_between_area_centres(journeys):
    """Criterion 5."""
    send("JobDelivered", DELIVERED)
    j = journey()
    assert j["listingId"] == L and j["donorType"] == "CATERER" and j["plates"] == 40
    assert j["pickupArea"]["id"] == "rohini" and j["siteArea"]["id"] == "karol-bagh"
    assert j["route"] == [[77.0822, 28.7383], [77.1909, 28.6519]]
    assert j["photoKey"] == "photos/food.jpg" and "photos/food.jpg" in j["photoUrl"]
    text = json.dumps(j)
    for secret in ("Sharma", "Sector 7", "V1", "Regharpura", "handover", "split"):
        assert secret not in text


class RoadStub:
    """Stands in for Amazon Location: a ~2.2 km road line from the exact pickup."""

    def __init__(self):
        self.calls = []

    def route(self, origin, dest, *, vehicle="CAR"):
        self.calls.append((origin, dest))
        lat, lng = origin
        return [[lng, lat + i * 0.001] for i in range(21)]


def test_journey_shows_trimmed_road_route_never_the_exact_ends(journeys, monkeypatch):
    from annasetu.adapters import wiring

    road = RoadStub()
    monkeypatch.setattr(wiring, "travel", lambda: road)
    send("JobDelivered", DELIVERED)
    send("JobDelivered", DELIVERED)  # duplicate event: still one stored route
    assert len(road.calls) <= 2 and road.calls[0][0] == (28.63, 77.21)
    j = journey()
    assert j["routeKind"] == "ROAD" and len(j["route"]) >= 2
    start, end = j["route"][0], j["route"][-1]
    assert start[1] > 28.63 + 0.0026  # ~300 m trimmed off the pickup end
    assert end[1] < 28.65 - 0.0026  # and off the far end
    assert "28.63," not in json.dumps(j)


def test_journey_falls_back_to_area_line_without_road_data(journeys):
    send("JobDelivered", DELIVERED)
    assert journey()["routeKind"] == "AREA"


def test_no_journey_before_the_first_delivery(journeys):
    assert journey() is None


def hide(put_membership, role="PLATFORM_ADMIN", sub="admin1"):
    put_membership(sub, role, None if role == "PLATFORM_ADMIN" else "d1")
    event = {
        "httpMethod": "POST",
        "resource": "/admin/journeys/{listingId}/hide",
        "headers": {"X-Active-Role": role if role == "PLATFORM_ADMIN" else f"{role}:d1"},
        "pathParameters": {"listingId": L},
        "body": None,
        "requestContext": {"authorizer": {"claims": {"sub": sub, "email": "a@x.in"}}},
    }
    res = impact_rest.handler(event, None)
    return res["statusCode"], json.loads(res["body"])


def test_hidden_journey_gives_way_to_the_next_one(journeys, put_membership, audit_log):
    """Criterion 6."""
    other = "01JLISTINGOTHER00000000000"
    journeys.put({**journeys.meta(), "pk": f"LST#{other}", "listingId": other})
    journeys.put(
        {
            "pk": f"LST#{other}",
            "sk": "JOB#J0",
            "jobId": "J0",
            "listingId": other,
            "siteId": "S1",
            "orgId": "O1",
            "state": "DELIVERED",
            "plates": 10,
            "deliveredAt": "2026-12-18T14:00:00+00:00",
            "gsi7pk": "ENTITY#J0",
            "gsi7sk": "META",
        }
    )
    older = {
        "detail": {
            "eventId": "e0",
            "type": "JobDelivered",
            "at": "2026-12-18T14:00:00+00:00",
            "listingId": other,
            "entityId": "J0",
            "data": {**DELIVERED, "plates": 10},
        }
    }
    from annasetu.handlers.events import impact_aggregator

    impact_aggregator.handler(older, None)
    send("JobDelivered", DELIVERED)
    assert journey()["listingId"] == L
    assert hide(put_membership) == (200, {"listingId": L, "journeyHidden": True})
    assert journey()["listingId"] == other
    assert "JOURNEY_HIDDEN" in [e["action"] for e in audit_log()]


def test_only_platform_admin_can_hide(journeys, put_membership):
    status, body = hide(put_membership, role="DONOR", sub="donor-user")
    assert status == 403


# --- role impact views (impact-dashboard 06) ---


def me(put_membership, sub, role, scope=None, period="today"):
    put_membership(sub, role, scope)
    event = {
        "httpMethod": "GET",
        "resource": "/impact/me",
        "headers": {"X-Active-Role": f"{role}:{scope}" if scope else role},
        "queryStringParameters": {"period": period},
        "pathParameters": None,
        "body": None,
        "requestContext": {"authorizer": {"claims": {"sub": sub, "email": "a@x.in"}}},
    }
    res = impact_rest.handler(event, None)
    return res["statusCode"], json.loads(res["body"])


@pytest.fixture
def delivered(impact_world, at_demo, monkeypatch):
    monkeypatch.setattr(impact_rest, "utc_now", public_impact.utc_now)
    send("ListingConfirmed", {"plates": 100, "verdict": "UNSAFE"}, event_id="e0", entity=L)
    send("JobDelivered", DELIVERED)
    return impact_world


def test_donor_sees_only_their_own_listings(delivered, put_membership):
    """Criterion 9."""
    status, body = me(put_membership, "donor-user", "DONOR", "d1")
    assert status == 200 and body["role"] == "DONOR", body
    assert body["totals"]["mealsServed"] == 40 and body["totals"]["platesListed"] == 100
    [listing] = body["listings"]
    assert listing["listingId"] == L
    assert (listing["delivered"], listing["served"], listing["notRecorded"]) == (40, 0, 40)
    assert "verdictCounts" not in json.dumps(body) and "unsafeAccepted" not in json.dumps(body)
    status, other = me(put_membership, "donor-2", "DONOR", "d2")
    assert other["totals"]["mealsServed"] == 0 and other["listings"] == []


def test_org_admin_sees_sites_meal_services_and_trend(delivered, put_membership):
    status, body = me(put_membership, "org-user", "ORG_ADMIN", "O1")
    assert body["totals"]["mealsServed"] == 40
    [site] = body["sites"]
    assert site["siteId"] == "S1" and site["mealsServed"] == 40
    assert site["mealServices"] == [
        {"mealServiceId": "ms-dinner", "name": "Dinner", "mealsServed": 40}
    ]
    assert body["trend"] == [{"date": "2026-12-18", "headcount": 100, "platesReceived": 0}]


def test_site_and_volunteer_summaries(delivered, put_membership):
    assert me(put_membership, "si-user", "SITE_INCHARGE", "S1")[1]["totals"]["mealsServed"] == 40
    assert me(put_membership, "V1", "VOLUNTEER", "O1")[1]["totals"]["mealsServed"] == 40
    assert me(put_membership, "V2", "VOLUNTEER", "O1")[1]["totals"]["mealsServed"] == 0


def test_platform_admin_gets_city_totals_and_fairness(delivered, put_membership):
    status, body = me(put_membership, "admin1", "PLATFORM_ADMIN")
    assert body["totals"]["mealsServed"] == 40
    assert body["fairness"][0]["areaId"] == "karol-bagh"


# --- safety metrics (impact-dashboard 07) ---


def safety(put_membership, sub, role, scope=None):
    put_membership(sub, role, scope)
    event = {
        "httpMethod": "GET",
        "resource": "/admin/safety-metrics",
        "headers": {"X-Active-Role": f"{role}:{scope}" if scope else role},
        "queryStringParameters": {"period": "today"},
        "pathParameters": None,
        "body": None,
        "requestContext": {"authorizer": {"claims": {"sub": sub, "email": "a@x.in"}}},
    }
    res = impact_rest.handler(event, None)
    return res["statusCode"], json.loads(res["body"])


def test_platform_admin_safety_metrics(delivered, put_membership):
    accept = {"entity": "JOB", "step": "DELIVERY", "decision": "ACCEPT", "verdict": "UNSAFE"}
    send("DecisionMade", accept, event_id="e5")
    reject = {"entity": "JOB", "step": "PICKUP", "decision": "REJECT", "reason": "Cold"}
    send("DecisionMade", reject, event_id="e6")
    send("JobDiscarded", {**DELIVERED, "reason": "SPILLED"}, event_id="e7")
    status, body = safety(put_membership, "admin1", "PLATFORM_ADMIN")
    assert status == 200
    assert body["verdictCounts"] == {"safe": 0, "caution": 0, "unsafe": 1}
    assert body["unsafeAccepted"] == 1
    assert body["rejections"] == [{"step": "PICKUP", "reason": "cold", "count": 1}]
    assert body["discards"] == [{"reason": "SPILLED", "count": 1}]
    assert body["outcomeNotRecorded"] == 40


@pytest.mark.parametrize(
    ("role", "scope"),
    [("DONOR", "d1"), ("ORG_ADMIN", "O1"), ("SITE_INCHARGE", "S1"), ("VOLUNTEER", "O1")],
)
def test_safety_metrics_never_for_non_admins(delivered, put_membership, role, scope):
    """Criterion 10."""
    status, body = safety(put_membership, f"{role}-user", role, scope)
    assert status == 403
    _, mine = me(put_membership, f"{role}-user", role, scope)
    text = json.dumps(mine)
    for field in ("verdictCounts", "unsafeAccepted", "rejections", "ByReason"):
        assert field not in text
    for view in ("hunger-gap", "funnel", "live-map", "meal-journey", "festive-calendar"):
        assert "verdictCounts" not in json.dumps(get("/x", None, view=view)[1])
