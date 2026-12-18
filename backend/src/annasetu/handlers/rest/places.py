"""Address search for sign-up (api.md §2): `GET /places/search?q=`, `GET /places/reverse`."""

from annasetu.adapters import wiring
from annasetu.handlers.rest import common
from annasetu.handlers.rest.common import Event, Response, api_handler, respond
from annasetu.services.errors import ServiceError, validation_failed

Q_MAX = 120


def _coord(raw: str | None, field: str, low: float, high: float) -> float:
    try:
        value = float(raw or "")
    except ValueError:
        raise validation_failed([{"field": field, "code": "REQUIRED"}]) from None
    if not low <= value <= high:
        raise validation_failed([{"field": field, "code": "OUT_OF_RANGE"}])
    return value


@api_handler
def handler(event: Event) -> Response:
    common.claims(event)  # signed-in only
    params = event.get("queryStringParameters") or {}
    language = "hi" if params.get("lang") == "hi" else "en"
    match event.get("resource"):
        case "/places/search":
            q = (params.get("q") or "").strip()
            if not 2 <= len(q) <= Q_MAX:
                raise validation_failed([{"field": "q", "code": "OUT_OF_RANGE"}])
            return respond(200, {"results": wiring.places().search(q, language=language)})
        case "/places/reverse":
            lat = _coord(params.get("lat"), "lat", -90, 90)
            lng = _coord(params.get("lng"), "lng", -180, 180)
            return respond(200, {"results": wiring.places().reverse(lat, lng, language=language)})
    raise ServiceError(404, "NOT_FOUND", "No such route")
