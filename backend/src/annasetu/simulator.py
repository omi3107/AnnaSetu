"""Demo Volunteer simulator (jobs-tracking 05, D39).

Drives a Job through the same REST API a phone uses: reads `GET /jobs/{id}` as
the Job's Volunteer, taps Start trip, and posts `simulated: true` positions
along a route to `POST /jobs/{id}/positions`, with the same checks as a real
phone. It walks the pickup leg, then waits for the pickup Decision, walks the
delivery leg, and stops when tracking stops (Hand-over).

Transports: `HttpTransport` (deployed API, a Volunteer ID token) and
`InProcessTransport` (calls the Jobs handler directly: local runs and tests).
Routes: Amazon Location Routes v2 (`LocationRoute`) or a straight line.
"""

import json
import time
import urllib.request
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol

from annasetu.domain.route_walk import Point, walk


class Transport(Protocol):
    def call(self, method: str, resource: str, job_id: str, body: Any = None) -> dict: ...


class SimulatorError(RuntimeError):
    pass


@dataclass(frozen=True)
class HttpTransport:
    """The deployed API. `token` is a seeded Volunteer's Cognito ID token."""

    base_url: str
    token: str
    active_role: str  # "VOLUNTEER:<orgId>"

    def call(self, method: str, resource: str, job_id: str, body: Any = None) -> dict:
        url = self.base_url.rstrip("/") + resource.replace("{id}", job_id)
        req = urllib.request.Request(
            url,
            method=method,
            data=None if body is None else json.dumps(body).encode(),
            headers={
                "Authorization": f"Bearer {self.token}",
                "X-Active-Role": self.active_role,
                "Content-Type": "application/json",
            },
        )
        with urllib.request.urlopen(req, timeout=15) as res:  # noqa: S310 - our own API URL
            return json.loads(res.read() or b"null")


@dataclass(frozen=True)
class InProcessTransport:
    """Calls the Jobs Lambda handler in this process (local runs, tests)."""

    user_id: str
    active_role: str

    def call(self, method: str, resource: str, job_id: str, body: Any = None) -> dict:
        from annasetu.handlers.rest import jobs as jobs_api

        event = {
            "httpMethod": method,
            "resource": resource,
            "headers": {"X-Active-Role": self.active_role},
            "pathParameters": {"id": job_id},
            "body": None if body is None else json.dumps(body),
            "requestContext": {"authorizer": {"claims": {"sub": self.user_id}}},
        }
        res = jobs_api.handler(event, None)
        out = json.loads(res["body"] or "null")
        if res["statusCode"] >= 400:
            raise SimulatorError(f"{res['statusCode']} {out['error']['code']}")
        return out


class RouteSource(Protocol):
    def route(self, start: Point, end: Point) -> list[Point]: ...


class StraightRoute:
    def route(self, start: Point, end: Point) -> list[Point]:
        return [start, end]


class LocationRoute:
    """Amazon Location Routes v2 road geometry (`LegGeometryFormat=Simple`)."""

    def __init__(self, client: Any, *, mode: str = "Scooter") -> None:
        self._client, self._mode = client, mode

    def route(self, start: Point, end: Point) -> list[Point]:
        out = self._client.calculate_routes(
            Origin=[start[1], start[0]],
            Destination=[end[1], end[0]],
            TravelMode=self._mode,
            LegGeometryFormat="Simple",
        )
        line: list[Point] = []
        for leg in out["Routes"][0]["Legs"]:
            line += [(lat, lng) for lng, lat in leg["Geometry"]["LineString"]]
        return line or [start, end]


def _point(p: dict | None) -> Point | None:
    return (float(p["lat"]), float(p["lng"])) if p and "lat" in p and "lng" in p else None


@dataclass
class Simulator:
    transport: Transport
    routes: RouteSource
    speed_kmh: float = 20.0
    step_s: float = 10.0
    batch: int = 1  # positions per POST (1 = one every step, like a phone)
    sleep: Callable[[float], None] = time.sleep
    now: Callable[[], datetime] = lambda: datetime.now(UTC)
    wait_polls: int = 60  # polls of `GET /jobs/{id}` while waiting at pickup

    def _post(self, job_id: str, points: Sequence[Point]) -> None:
        for i in range(0, len(points), self.batch):
            fixes = [
                {"lat": lat, "lng": lng, "accuracyM": 10, "at": self.now().isoformat()}
                for lat, lng in points[i : i + self.batch]
            ]
            body = {"positions": fixes, "simulated": True}
            self.transport.call("POST", "/jobs/{id}/positions", job_id, body)
            self.sleep(self.step_s * len(fixes))

    def run(self, job_id: str, *, start: Point | None = None) -> str:
        """Walk the Job's legs. Returns the state when tracking stopped."""
        job = self.transport.call("GET", "/jobs/{id}", job_id)
        pickup, site = _point(job.get("pickupAddress")), _point(job.get("siteLocation"))
        if pickup is None or site is None:
            raise SimulatorError("Job has no addresses: is this the Job's Volunteer?")
        if job["state"] == "ASSIGNED":
            if not job.get("tripStartedAt"):
                job = self.transport.call("POST", "/jobs/{id}/start-trip", job_id, {})
            origin = start or (pickup[0] - 0.02, pickup[1] - 0.02)  # ~3 km away
            self._post(job_id, walk(self.routes.route(origin, pickup), **self._pace()))
            for _ in range(self.wait_polls):  # waiting for the Pickup Checklist
                job = self.transport.call("GET", "/jobs/{id}", job_id)
                if job["state"] != "ASSIGNED":
                    break
                self.sleep(self.step_s)
        if job["state"] == "PICKED_UP":
            self._post(job_id, walk(self.routes.route(pickup, site), **self._pace()))
        return str(job["state"])

    def _pace(self) -> dict[str, float]:
        return {"speed_kmh": self.speed_kmh, "step_s": self.step_s}
