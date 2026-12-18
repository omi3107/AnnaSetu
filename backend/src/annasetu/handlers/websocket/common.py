"""Shared bits for WebSocket route handlers."""

import json
from typing import Any

from annasetu.domain.roles import ActiveRole


def caller(event: dict[str, Any]) -> ActiveRole:
    """The role the $connect authorizer approved; API Gateway passes it to every route."""
    ctx = event["requestContext"]["authorizer"]
    return ActiveRole(user_id=ctx["userId"], role=ctx["role"], scope_id=ctx.get("scopeId") or None)


def reply(body: dict[str, Any], status: int = 200) -> dict[str, Any]:
    return {"statusCode": status, "body": json.dumps(body)}
