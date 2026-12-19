"""Public impact dashboard (api.md §11; impact-dashboard 02–05). No sign-in (D50).

Responses are area-level only (D27) and cached ~60 s: per Lambda container and by
`Cache-Control` for browsers / a CDN (criterion 7).
"""

import time
from collections.abc import Callable
from typing import Any

from annasetu.adapters import wiring
from annasetu.domain.timefmt import utc_now
from annasetu.handlers.events import impact_aggregator
from annasetu.handlers.rest.common import Event, Response, api_handler, respond
from annasetu.services import impact
from annasetu.services.errors import ServiceError

_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}


def cached(
    key: str,
    ttl: int,
    build: Callable[[], dict[str, Any]],
    *,
    clock: Callable[[], float] = time.monotonic,
) -> dict[str, Any]:
    hit = _CACHE.get(key)
    if hit and hit[0] > clock():
        return hit[1]
    body = build()
    _CACHE[key] = (clock() + ttl, body)
    return body


def _public(status: int, body: Any, ttl: int) -> Response:
    out = respond(status, body)
    out["headers"]["Cache-Control"] = f"public, max-age={ttl}"
    return out


def ports() -> impact.ImpactPorts:
    p = impact_aggregator.ports()
    p.media = wiring.media_store()  # presigned GET for the journey's food photo only
    return p


@api_handler
def handler(event: Event) -> Response:
    params = event.get("queryStringParameters") or {}
    p = ports()
    ttl = p.rules.cache_s // 2  # Lambda + browser caches stack: worst case cache_s (criterion 7)
    city = impact.check_city(p, params.get("city"))
    period = impact.parse_period(params.get("period"))
    view = (event.get("pathParameters") or {}).get("view")
    resource = event.get("resource")
    if resource == "/public/impact":
        key = f"tiles|{city}|{period}"
        body = cached(
            key, ttl, lambda: impact.public_impact(p, city=city, period=period, now=utc_now())
        )
        return _public(200, body, ttl)
    if resource == "/public/impact/views/{view}":
        key = f"view|{view}|{city}|{period}"
        body = cached(
            key,
            ttl,
            lambda: impact.public_view(p, str(view), city=city, period=period, now=utc_now()),
        )
        return _public(200, body, ttl)
    raise ServiceError(404, "NOT_FOUND", "No such route")
