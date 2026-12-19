"""Notifications, role holders and push subscriptions in the `core` table.

- Notification: `USER#<userId>` / `NOTIF#<notificationId>` (ULID, so sk sorts by time).
  TTL 30 days. While open and closable it carries GSI8 `CLOSE#<closeKey>` /
  `<type>#<userId>` so close-on-act finds it; closing removes those keys (sparse).
- Dedupe marker: `USER#<userId>` / `NOTIFKEY#<dedupeKey>`, written in the same
  transaction as the Notification with `attribute_not_exists` (D34).
- Role holders: RoleMemberships carry GSI8 `MEMBERS#<role>[#<scopeId>]` / `USER#<id>`.
- PushSubscription: `USER#<userId>` / `PUSH#<subscriptionId>` (D90).
"""

from collections.abc import Mapping, Sequence
from typing import Any

from botocore.exceptions import ClientError

from annasetu.adapters.dynamo_codec import to_attr, to_item
from annasetu.adapters.matching_store import MatchingStore

RETENTION_S = 30 * 24 * 3600


def member_index(role: str, scope_id: str | None, user_id: str) -> dict[str, str]:
    """GSI8 attributes for an ACTIVE RoleMembership (who holds this role here)."""
    pk = f"MEMBERS#{role}#{scope_id}" if scope_id else f"MEMBERS#{role}"
    return {"gsi8pk": pk, "gsi8sk": f"USER#{user_id}"}


def notification_key(user_id: str, notification_id: str) -> dict[str, str]:
    return {"pk": f"USER#{user_id}", "sk": f"NOTIF#{notification_id}"}


class NotificationStore(MatchingStore):
    # --- Role holders ----------------------------------------------------------------

    def members(self, role: str, scope_id: str | None = None) -> list[str]:
        pk = f"MEMBERS#{role}#{scope_id}" if scope_id else f"MEMBERS#{role}"
        rows = self._query(
            IndexName="GSI8",
            KeyConditionExpression="gsi8pk = :pk",
            ExpressionAttributeValues={":pk": to_attr(pk)},
        )
        return sorted(
            r["gsi8sk"].removeprefix("USER#") for r in rows if r.get("status", "ACTIVE") == "ACTIVE"
        )

    # --- Notifications ---------------------------------------------------------------

    def put_once(self, item: Mapping[str, Any]) -> bool:
        """Store a Notification unless its dedupe key exists. False on a duplicate."""
        user = f"USER#{item['userId']}"
        marker = {
            "pk": user,
            "sk": f"NOTIFKEY#{item['dedupeKey']}",
            "notificationId": item["notificationId"],
            "ttl": item["ttl"],
        }
        try:
            self._db.transact_write_items(
                TransactItems=[
                    {
                        "Put": {
                            "TableName": self._table,
                            "Item": to_item(marker),
                            "ConditionExpression": "attribute_not_exists(pk)",
                        }
                    },
                    {"Put": {"TableName": self._table, "Item": to_item(dict(item))}},
                ]
            )
        except ClientError as e:
            if e.response["Error"]["Code"] == "TransactionCanceledException":
                reasons = e.response.get("CancellationReasons") or []
                if any(r.get("Code") == "ConditionalCheckFailed" for r in reasons) or not reasons:
                    return False
            raise
        return True

    def set_channels(
        self, user_id: str, notification_id: str, channels: Mapping[str, bool]
    ) -> None:
        self._db.update_item(
            TableName=self._table,
            Key=to_item(notification_key(user_id, notification_id)),
            UpdateExpression="SET channelsSent = :c",
            ExpressionAttributeValues={":c": to_attr(dict(channels))},
        )

    def open_to_close(self, close_key: str, types: Sequence[str]) -> list[dict[str, Any]]:
        rows = self._query(
            IndexName="GSI8",
            KeyConditionExpression="gsi8pk = :pk",
            ExpressionAttributeValues={":pk": to_attr(f"CLOSE#{close_key}")},
        )
        return [r for r in rows if r.get("type") in types]

    def close(self, user_id: str, notification_id: str, *, at: str, by_role: str) -> bool:
        """Set `closedAt` once. False if already closed."""
        try:
            self._db.update_item(
                TableName=self._table,
                Key=to_item(notification_key(user_id, notification_id)),
                UpdateExpression="SET closedAt = :at, closedByRole = :by REMOVE gsi8pk, gsi8sk",
                ConditionExpression="attribute_exists(pk) AND attribute_not_exists(closedAt)",
                ExpressionAttributeValues={":at": to_attr(at), ":by": to_attr(by_role)},
            )
        except ClientError as e:
            if e.response["Error"]["Code"] == "ConditionalCheckFailedException":
                return False
            raise
        return True

    def inbox(
        self,
        user_id: str,
        *,
        role: str,
        scope_id: str | None,
        unread: bool = False,
        action_needed: bool = False,
        now_epoch: int,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """Newest first, for one active role. Expired rows (TTL not yet swept) are left out."""
        rows = self._query(
            KeyConditionExpression="pk = :pk AND begins_with(sk, :sk)",
            ExpressionAttributeValues={
                ":pk": to_attr(f"USER#{user_id}"),
                ":sk": to_attr("NOTIF#"),
            },
            ScanIndexForward=False,
        )
        out = []
        for r in rows:
            if r.get("role") != role or r.get("scopeId") != scope_id:
                continue
            if int(r.get("ttl") or 0) <= now_epoch:
                continue
            if unread and r.get("readAt"):
                continue
            if action_needed and not r.get("actionNeeded"):
                continue
            out.append(r)
            if len(out) >= limit:
                break
        return out

    def notification(self, user_id: str, notification_id: str) -> dict[str, Any] | None:
        return self.get(notification_key(user_id, notification_id))

    def mark_read(self, user_id: str, notification_id: str, *, at: str) -> None:
        self._db.update_item(
            TableName=self._table,
            Key=to_item(notification_key(user_id, notification_id)),
            UpdateExpression="SET readAt = if_not_exists(readAt, :at)",
            ConditionExpression="attribute_exists(pk)",
            ExpressionAttributeValues={":at": to_attr(at)},
        )

    # --- Push subscriptions ------------------------------------------------------------

    def save_push(self, item: Mapping[str, Any]) -> None:
        row = {"pk": f"USER#{item['userId']}", "sk": f"PUSH#{item['subscriptionId']}", **item}
        self._db.put_item(TableName=self._table, Item=to_item(row))

    def push_subscriptions(self, user_id: str) -> list[dict[str, Any]]:
        return self._query(
            KeyConditionExpression="pk = :pk AND begins_with(sk, :sk)",
            ExpressionAttributeValues={
                ":pk": to_attr(f"USER#{user_id}"),
                ":sk": to_attr("PUSH#"),
            },
        )

    def delete_push(self, user_id: str, subscription_id: str) -> bool:
        out = self._db.delete_item(
            TableName=self._table,
            Key=to_item({"pk": f"USER#{user_id}", "sk": f"PUSH#{subscription_id}"}),
            ReturnValues="ALL_OLD",
        )
        return "Attributes" in out
