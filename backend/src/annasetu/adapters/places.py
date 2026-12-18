"""Address search (Amazon Location Places, India only) and a fake for local runs.

Results are `{text, lat, lng, area, city}`, the Donor `pickupAddress` shape.
`area` is shown in place of the address before a Job is accepted (D27).
"""

from typing import Any

MAX_RESULTS = 5


def _place(p: dict[str, Any]) -> dict[str, Any]:
    lng, lat = p["Geometry"]["Point"]
    area = p.get("Neighborhood") or p.get("SubMunicipality") or p.get("SubRegion") or ""
    city = p.get("Municipality") or p.get("Region") or ""
    return {
        "text": p.get("Label", ""),
        "lat": round(lat, 6),
        "lng": round(lng, 6),
        "area": area or city,
        "city": city.lower(),
    }


class LocationPlaces:
    def __init__(self, client: Any, *, index: str) -> None:
        self._client = client
        self._index = index

    def search(self, text: str, *, language: str = "en") -> list[dict[str, Any]]:
        out = self._client.search_place_index_for_text(
            IndexName=self._index,
            Text=text,
            FilterCountries=["IND"],
            MaxResults=MAX_RESULTS,
            Language=language,
        )
        return [_place(r["Place"]) for r in out["Results"]]

    def reverse(self, lat: float, lng: float, *, language: str = "en") -> list[dict[str, Any]]:
        out = self._client.search_place_index_for_position(
            IndexName=self._index, Position=[lng, lat], MaxResults=1, Language=language
        )
        return [_place(r["Place"]) for r in out["Results"]]


_FAKE = [
    {"text": "Sector 7, Rohini, Delhi", "lat": 28.7041, "lng": 77.1025, "area": "Rohini"},
    {"text": "Lajpat Nagar II, Delhi", "lat": 28.5677, "lng": 77.2433, "area": "Lajpat Nagar"},
    {"text": "Shahdara, Delhi", "lat": 28.6731, "lng": 77.2894, "area": "Shahdara"},
]


class FakePlaces:
    """Fixed Delhi places: local dev and tests without AWS (no Location charges)."""

    def search(self, text: str, *, language: str = "en") -> list[dict[str, Any]]:
        q = text.strip().lower()
        return [{**p, "city": "delhi"} for p in _FAKE if q and q in p["text"].lower()]

    def reverse(self, lat: float, lng: float, *, language: str = "en") -> list[dict[str, Any]]:
        near = min(_FAKE, key=lambda p: (p["lat"] - lat) ** 2 + (p["lng"] - lng) ** 2)
        return [{**near, "lat": lat, "lng": lng, "city": "delhi"}]
