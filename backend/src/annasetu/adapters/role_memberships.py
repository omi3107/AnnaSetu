"""Is a RoleMembership active? (D76, data-model §2.1: `USER#<id>` / `ROLE#<role>#<scopeId>`)."""

from typing import Any

from annasetu.domain.roles import ActiveRole


def role_membership_key(role: ActiveRole) -> dict[str, dict[str, str]]:
    sk = f"ROLE#{role.role}#{role.scope_id}" if role.scope_id else f"ROLE#{role.role}"
    return {"pk": {"S": f"USER#{role.user_id}"}, "sk": {"S": sk}}


class RoleMemberships:
    def __init__(self, dynamodb_client: Any, *, table: str) -> None:
        self._db = dynamodb_client
        self._table = table

    def is_active(self, role: ActiveRole) -> bool:
        item = self._db.get_item(
            TableName=self._table,
            Key=role_membership_key(role),
            ProjectionExpression="#s",
            ExpressionAttributeNames={"#s": "status"},
            ConsistentRead=True,
        ).get("Item")
        return bool(item) and item.get("status", {}).get("S") == "ACTIVE"
