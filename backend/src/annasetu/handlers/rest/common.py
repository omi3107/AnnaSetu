"""Shared REST plumbing: claims from the Cognito authorizer, JSON in/out, errors.

API Gateway's Cognito authorizer checks the ID token; handlers read the claims
it passes on. Errors follow api.md §1 `{ error: { code, message, details } }`.
"""

import functools
import json
import logging
from collections.abc import Callable
from typing import Any

from annasetu.adapters.unit_of_work import ConflictError
from annasetu.services.errors import ServiceError

log = logging.getLogger(__name__)

# Bearer tokens (no cookies), so any origin is safe; tighten to the Amplify domain later.
CORS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Authorization,Content-Type,Idempotency-Key,X-Active-Role",
}

Event = dict[str, Any]
Response = dict[str, Any]


def respond(status: int, body: Any = None) -> Response:
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json", "Cache-Control": "no-store", **CORS},
        "body": "" if body is None else json.dumps(body, default=str),
    }


def error(status: int, code: str, message: str, details: dict | None = None) -> Response:
    return respond(status, {"error": {"code": code, "message": message, "details": details or {}}})


def claims(event: Event) -> dict[str, Any]:
    found = ((event.get("requestContext") or {}).get("authorizer") or {}).get("claims") or {}
    if not found.get("sub"):
        raise ServiceError(401, "UNAUTHENTICATED", "Sign in again")
    return found


def header(event: Event, name: str) -> str | None:
    for key, value in (event.get("headers") or {}).items():
        if key.lower() == name.lower():
            return value
    return None


def json_body(event: Event) -> dict[str, Any]:
    try:
        body = json.loads(event.get("body") or "{}")
    except json.JSONDecodeError:
        raise ServiceError(400, "VALIDATION_FAILED", "Body must be JSON") from None
    if not isinstance(body, dict):
        raise ServiceError(400, "VALIDATION_FAILED", "Body must be a JSON object")
    return body


def path_param(event: Event, name: str) -> str:
    value = (event.get("pathParameters") or {}).get(name)
    if not value:
        raise ServiceError(404, "NOT_FOUND", "Not found")
    return value


def api_handler(fn: Callable[[Event], Response]) -> Callable[[Event, Any], Response]:
    """Map ServiceError/ConflictError to api.md errors; hide anything unexpected."""

    @functools.wraps(fn)
    def wrapper(event: Event, context: Any) -> Response:
        try:
            return fn(event)
        except ServiceError as e:
            return error(e.status, e.code, str(e), e.details)
        except ConflictError:
            return error(409, "VERSION_CONFLICT", "Changed meanwhile; reload and try again")
        except Exception:
            request_id = getattr(context, "aws_request_id", None)
            log.exception("Unhandled error", extra={"requestId": request_id})
            return error(500, "INTERNAL", "Something went wrong", {"requestId": request_id})

    return wrapper
