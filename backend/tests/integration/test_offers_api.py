"""Offers REST routes and the ListingConfirmed consumer (matching-offers ticket 04)."""

import json
from datetime import timedelta

import pytest

from annasetu.handlers.events import matching as matching_events
from annasetu.handlers.rest import offers


@pytest.fixture
def frozen(monkeypatch, world):
    t = {"now": world.NOW}
    monkeypatch.setattr(offers, "utc_now", lambda: t["now"])
    monkeypatch.setattr(matching_events, "utc_now", lambda: t["now"])
    return t


@pytest.fixture
def planned(rest_env, world, frozen):
    world.site("S1", 80)
    world.listing(60)
    out = matching_events.handler(
        {"detail": {"eventId": "evt-1", "type": "ListingConfirmed", "listingId": world.LISTING}},
        None,
    )
    assert out == {"outcome": "OFFERED"}
    return world.shares()[0]


def call(api_event, put_membership, method, resource, path_params, body=None, sub="u-s1"):
    put_membership(sub, "SITE_INCHARGE", "S1")
    event = api_event(
        method,
        resource=resource,
        path_params=path_params,
        body=body,
        sub=sub,
        headers={"X-Active-Role": "SITE_INCHARGE:S1"},
    )
    res = offers.handler(event, None)
    return res["statusCode"], json.loads(res["body"] or "null")


def test_duplicate_listing_confirmed_event_is_skipped(planned, world):
    again = matching_events.handler(
        {"detail": {"eventId": "evt-1", "type": "ListingConfirmed", "listingId": world.LISTING}},
        None,
    )
    assert again is None
    assert len(world.shares()) == 1


def test_inbox_lists_the_offer(api_event, put_membership, planned):
    status, body = call(
        api_event, put_membership, "GET", "/sites/{siteId}/offers", {"siteId": "S1"}
    )
    assert status == 200
    assert [o["shareId"] for o in body["items"]] == [planned["shareId"]]


def test_inbox_times_out_an_offer_whose_timer_was_lost(api_event, put_membership, planned, frozen):
    frozen["now"] += timedelta(hours=1)
    status, body = call(
        api_event, put_membership, "GET", "/sites/{siteId}/offers", {"siteId": "S1"}
    )
    assert status == 200 and body["items"] == []


def test_accept_then_second_accept_is_409(api_event, put_membership, planned, frozen):
    frozen["now"] += timedelta(minutes=1)
    path = {"id": planned["shareId"]}
    status, body = call(api_event, put_membership, "POST", "/shares/{id}/accept", path, {})
    assert status == 200 and body["share"]["state"] == "ACCEPTED"
    status, body = call(api_event, put_membership, "POST", "/shares/{id}/accept", path, {})
    assert (status, body["error"]["code"]) == (409, "SHARE_NOT_OFFERED")


def test_partial_accept_over_offered_is_400(api_event, put_membership, planned, frozen):
    path = {"id": planned["shareId"]}
    status, body = call(
        api_event, put_membership, "POST", "/shares/{id}/accept", path, {"plates": 999}
    )
    assert (status, body["error"]["code"]) == (400, "VALIDATION_FAILED")


def donor_call(api_event, put_membership, handler, method, resource, path_params, body=None):
    put_membership("u-donor", "DONOR", "d1")
    event = api_event(
        method,
        resource=resource,
        path_params=path_params,
        body=body,
        sub="u-donor",
        headers={"X-Active-Role": "DONOR:d1"},
    )
    res = handler(event, None)
    return res["statusCode"], json.loads(res["body"] or "null")


def test_donor_reduces_plates_then_withdraws(api_event, put_membership, planned, world):
    from annasetu.handlers.rest import listings

    path = {"id": world.LISTING}
    status, body = donor_call(
        api_event, put_membership, listings.handler, "PATCH", "/listings/{id}", path, {"plates": 40}
    )
    assert (status, body["plates"]) == (200, 40)
    status, body = donor_call(
        api_event, put_membership, listings.handler, "GET", "/listings/{id}", path
    )
    assert status == 200 and body["shares"][0]["platesOffered"] == 40
    status, body = donor_call(
        api_event, put_membership, offers.handler, "POST", "/listings/{id}/withdraw", path, {}
    )
    assert (status, body["state"]) == (200, "WITHDRAWN")
