"""Route times pickup → Sites (Amazon Location Routes v2, D64, D87).

One matrix call per planning round (one origin, many Sites), by car or scooter.
Results are cached per Listing for 10 min in the Lambda container, so a replan
within that time makes no new call. If the service fails, or a Site has no
route, the leg is a straight-line estimate and `estimated` says so.
"""

import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Protocol

from annasetu.domain.matching import TravelLeg
from annasetu.domain.timefmt import utc_now

Point = tuple[float, float]  # (lat, lng)
TRAVEL_MODES = {"CAR": "Car", "SCOOTER": "Scooter"}
TRAVEL_ESTIMATED = "TRAVEL_ESTIMATED"


class TravelTimes(Protocol):
    """Route time pickup → each Site; real (Routes v2) or fake (tests, no ROUTES_ENABLED)."""

    def legs(
        self, listing_id: str, origin: Point, sites: Mapping[str, Point], *, vehicle: str = "CAR"
    ) -> "TravelResult": ...


@dataclass(frozen=True)
class TravelResult:
    legs: Mapping[str, TravelLeg]
    estimated_site_ids: frozenset[str]

    @property
    def estimated(self) -> bool:
        return bool(self.estimated_site_ids)


def straight_line_km(a: Point, b: Point) -> float:
    lat1, lng1, lat2, lng2 = map(math.radians, (*a, *b))
    h = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    )
    return 2 * 6371.0 * math.asin(math.sqrt(h))


@dataclass(frozen=True)
class Fallback:
    road_factor: float
    speed_kmh: Mapping[str, float]

    @classmethod
    def from_rules_data(cls, data: Mapping[str, Any]) -> "Fallback":
        f = data["travelFallback"]
        return cls(float(f["roadFactor"]), {k: float(v) for k, v in f["speedKmh"].items()})

    def leg(self, origin: Point, dest: Point, vehicle: str) -> TravelLeg:
        km = straight_line_km(origin, dest) * self.road_factor
        return TravelLeg(round(km, 2), math.ceil(km / self.speed_kmh[vehicle] * 60))


class _Cache:
    def __init__(self, ttl: timedelta, now: Callable[[], datetime]) -> None:
        self._ttl, self._now = ttl, now
        self._items: dict[tuple[str, str], tuple[datetime, TravelResult]] = {}

    def get(self, key: tuple[str, str], site_ids: set[str]) -> TravelResult | None:
        hit = self._items.get(key)
        if hit is None or self._now() - hit[0] >= self._ttl:
            return None
        result = hit[1]
        if not site_ids <= set(result.legs):
            return None
        return TravelResult(
            {s: result.legs[s] for s in site_ids}, result.estimated_site_ids & site_ids
        )

    def put(self, key: tuple[str, str], result: TravelResult) -> None:
        self._items[key] = (self._now(), result)


class LocationTravel:
    """Amazon Location Routes v2 `CalculateRouteMatrix` (client: boto3 `geo-routes`)."""

    def __init__(
        self,
        client: Any,
        fallback: Fallback,
        *,
        cache_ttl: timedelta,
        now: Callable[[], datetime] = utc_now,
    ) -> None:
        self._client, self._fallback = client, fallback
        self._cache = _Cache(cache_ttl, now)

    def legs(
        self, listing_id: str, origin: Point, sites: Mapping[str, Point], *, vehicle: str = "CAR"
    ) -> TravelResult:
        if not sites:
            return TravelResult({}, frozenset())
        key = (listing_id, vehicle)
        cached = self._cache.get(key, set(sites))
        if cached is not None:
            return cached
        ids = sorted(sites)
        try:
            out = self._client.calculate_route_matrix(
                Origins=[{"Position": [origin[1], origin[0]]}],
                Destinations=[{"Position": [sites[s][1], sites[s][0]]} for s in ids],
                TravelMode=TRAVEL_MODES[vehicle],
                OptimizeRoutingFor="FastestRoute",
                DepartNow=True,
                RoutingBoundary={"Unbounded": True},
            )
            row = out["RouteMatrix"][0]
        except Exception:  # noqa: BLE001 — any service failure → straight-line estimate
            row = [{"Error": "ServiceFailed"}] * len(ids)
        legs, estimated = {}, set()
        for site_id, cell in zip(ids, row, strict=True):
            if cell.get("Error"):
                legs[site_id] = self._fallback.leg(origin, sites[site_id], vehicle)
                estimated.add(site_id)
            else:
                legs[site_id] = TravelLeg(
                    round(cell["Distance"] / 1000, 2), math.ceil(cell["Duration"] / 60)
                )
        result = TravelResult(legs, frozenset(estimated))
        if not estimated:
            self._cache.put(key, result)
        return result

    def route(
        self, origin: Point, dest: Point, *, vehicle: str = "CAR"
    ) -> list[list[float]] | None:
        """Road line [lng, lat]… origin → dest (`CalculateRoutes`); None if the service fails."""
        try:
            out = self._client.calculate_routes(
                Origin=[origin[1], origin[0]],
                Destination=[dest[1], dest[0]],
                TravelMode=TRAVEL_MODES[vehicle],
                LegGeometryFormat="Simple",
            )
            line: list[list[float]] = []
            for leg in out["Routes"][0]["Legs"]:
                line.extend(leg["Geometry"]["LineString"])
        except Exception:  # noqa: BLE001 — no road line → the journey keeps the area line
            return None
        return line or None


class FakeTravel:
    """Straight-line estimates only: local runs and tests without AWS."""

    def __init__(self, fallback: Fallback) -> None:
        self._fallback = fallback

    def legs(
        self, listing_id: str, origin: Point, sites: Mapping[str, Point], *, vehicle: str = "CAR"
    ) -> TravelResult:
        legs = {s: self._fallback.leg(origin, p, vehicle) for s, p in sites.items()}
        return TravelResult(legs, frozenset(legs))

    def route(
        self, origin: Point, dest: Point, *, vehicle: str = "CAR"
    ) -> list[list[float]] | None:
        return None  # no road data without AWS
