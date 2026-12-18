"""$connect authorizer: `?token=<Cognito ID token>&role=<ROLE>:<scopeId>` (api.md §14).

Allows only a valid ID token whose user holds that role (ACTIVE RoleMembership,
D76). Fails closed: no user pool configured means every connection is denied.
"""

import functools
import logging
from typing import Any

from annasetu.adapters import wiring
from annasetu.adapters.cognito_tokens import CognitoTokenVerifier, InvalidToken
from annasetu.adapters.role_memberships import RoleMemberships
from annasetu.domain.roles import parse_active_role

log = logging.getLogger(__name__)


def _policy(effect: str, resource: str, principal: str, context: dict | None = None) -> dict:
    out: dict[str, Any] = {
        "principalId": principal,
        "policyDocument": {
            "Version": "2012-10-17",
            "Statement": [{"Action": "execute-api:Invoke", "Effect": effect, "Resource": resource}],
        },
    }
    if context:
        out["context"] = context
    return out


def authorize(
    event: dict[str, Any],
    *,
    verifier: CognitoTokenVerifier | None,
    memberships: RoleMemberships,
) -> dict[str, Any]:
    resource = event["methodArn"]
    params = event.get("queryStringParameters") or {}
    deny = _policy("Deny", resource, "anonymous")
    if verifier is None:
        log.error("WebSocket authorizer has no user pool configured; denying")
        return deny
    try:
        claims = verifier.verify(params.get("token", ""))
        role = parse_active_role(params.get("role", ""), user_id=claims["sub"])
    except (InvalidToken, ValueError) as e:
        log.info("WebSocket connect denied: %s", e)
        return deny
    if not memberships.is_active(role):
        log.info("WebSocket connect denied: role not held", extra={"role": role.role})
        return deny
    return _policy(
        "Allow",
        resource,
        role.user_id,
        {"userId": role.user_id, "role": role.role, "scopeId": role.scope_id or ""},
    )


@functools.cache
def _deps() -> dict[str, Any]:
    return {"verifier": wiring.token_verifier(), "memberships": wiring.role_memberships()}


def handler(event: dict[str, Any], context: Any) -> dict[str, Any]:  # noqa: ARG001
    return authorize(event, **_deps())
