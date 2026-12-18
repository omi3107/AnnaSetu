"""Address search routes; Amazon Location mapping checked with a stub client."""

import json

import pytest

from annasetu.adapters.places import LocationPlaces
from annasetu.handlers.rest import places

pytestmark = pytest.mark.usefixtures("rest_env")


def call(api_event, resource, params):
    event = api_event("GET", resource=resource)
    event["queryStringParameters"] = params
    res = places.handler(event, None)
    return res["statusCode"], json.loads(res["body"])


def test_search_uses_fake_without_place_index(api_event):
    status, body = call(api_event, "/places/search", {"q": "rohini"})
    assert status == 200 and body["results"][0]["area"] == "Rohini"


def test_reverse_returns_given_point(api_event):
    status, body = call(api_event, "/places/reverse", {"lat": "28.57", "lng": "77.24"})
    assert status == 200
    assert body["results"][0]["area"] == "Lajpat Nagar" and body["results"][0]["lat"] == 28.57


@pytest.mark.parametrize(
    "resource, params",
    [
        ("/places/search", {"q": "a"}),
        ("/places/reverse", {"lat": "x", "lng": "77"}),
        ("/places/reverse", {"lat": "95", "lng": "77"}),
    ],
)
def test_bad_query_is_400(api_event, resource, params):
    assert call(api_event, resource, params)[0] == 400


class StubLocation:
    def __init__(self):
        self.kwargs = None

    def search_place_index_for_text(self, **kwargs):
        self.kwargs = kwargs
        place = {
            "Label": "Sector 7, Rohini, New Delhi, IND",
            "Geometry": {"Point": [77.1025, 28.7041]},
            "Neighborhood": "Rohini",
            "Municipality": "New Delhi",
        }
        return {"Results": [{"Place": place}]}


def test_location_places_maps_results_and_filters_india():
    stub = StubLocation()
    out = LocationPlaces(stub, index="idx").search("rohini")
    assert stub.kwargs["FilterCountries"] == ["IND"] and stub.kwargs["IndexName"] == "idx"
    assert out == [
        {
            "text": "Sector 7, Rohini, New Delhi, IND",
            "lat": 28.7041,
            "lng": 77.1025,
            "area": "Rohini",
            "city": "new delhi",
        }
    ]
