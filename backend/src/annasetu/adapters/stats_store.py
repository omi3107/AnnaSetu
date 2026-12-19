"""The `stats` table (data-model §3.3): impact counters per scope and period.

`apply` writes one event's counters with atomic ADD in a single transaction together
with an `EVT#<eventId>` marker, so the same event counts exactly once (criterion 8)
even if a write fails halfway or EventBridge redelivers.
"""

import time
from collections.abc import Callable, Mapping, Sequence
from decimal import Decimal
from typing import Any

from botocore.exceptions import ClientError

from annasetu.adapters.dynamo_codec import from_item, to_attr, to_item

MARKER_TTL_S = 7 * 24 * 3600  # longer than EventBridge's retry window
_MAX_ITEMS = 100  # TransactWriteItems limit


def _plain(value: Any) -> Any:
    """Decimals back to int / float so services can do arithmetic."""
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    return value


class StatsStore:
    def __init__(
        self, dynamodb_client: Any, *, table: str, clock: Callable[[], float] = time.time
    ) -> None:
        self._db = dynamodb_client
        self._table = table
        self._clock = clock

    def apply(
        self,
        event_id: str,
        delta: Mapping[tuple[str, str], Mapping[str, float]],
        puts: Sequence[Mapping[str, Any]] = (),
    ) -> bool:
        """Add the counters (and put `puts` items) once. False when already applied."""
        items: list[dict[str, Any]] = [
            {
                "Put": {
                    "TableName": self._table,
                    "Item": to_item(
                        {
                            "pk": f"EVT#{event_id}",
                            "sk": "APPLIED",
                            "ttl": int(self._clock()) + MARKER_TTL_S,
                        }
                    ),
                    "ConditionExpression": "attribute_not_exists(pk)",
                }
            }
        ]
        for (scope, period), fields in delta.items():
            nonzero = {k: v for k, v in fields.items() if v}
            if not nonzero:
                continue
            names = {f"#f{i}": k for i, k in enumerate(nonzero)}  # names may contain dots
            values = {f":v{i}": to_attr(v) for i, v in enumerate(nonzero.values())}
            items.append(
                {
                    "Update": {
                        "TableName": self._table,
                        "Key": to_item({"pk": scope, "sk": period}),
                        "UpdateExpression": "ADD "
                        + ", ".join(f"#f{i} :v{i}" for i in range(len(nonzero))),
                        "ExpressionAttributeNames": names,
                        "ExpressionAttributeValues": values,
                    }
                }
            )
        items += [{"Put": {"TableName": self._table, "Item": to_item(i)}} for i in puts]
        if len(items) > _MAX_ITEMS:
            raise ValueError(f"One event touches too many Stats rows ({len(items) - 1})")
        try:
            self._db.transact_write_items(TransactItems=items)
        except ClientError as e:
            reasons = e.response.get("CancellationReasons") or []
            if reasons and reasons[0].get("Code") == "ConditionalCheckFailed":
                return False
            raise
        return True

    def rows(self, scope: str, start_day: str, end_day: str) -> list[dict[str, Any]]:
        """DAY rows of a scope between two ISO dates (inclusive)."""
        out: list[dict[str, Any]] = []
        kwargs: dict[str, Any] = {
            "TableName": self._table,
            "KeyConditionExpression": "pk = :pk AND sk BETWEEN :a AND :b",
            "ExpressionAttributeValues": {
                ":pk": to_attr(scope),
                ":a": to_attr(f"DAY#{start_day}"),
                ":b": to_attr(f"DAY#{end_day}"),
            },
        }
        while True:
            page = self._db.query(**kwargs)
            out += [_plain(from_item(i)) for i in page.get("Items", [])]
            if "LastEvaluatedKey" not in page:
                return out
            kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]

    def recent_journeys(self, city: str, limit: int = 20) -> list[dict[str, Any]]:
        """Newest confirmed Deliveries first (journey index, impact-dashboard 05)."""
        page = self._db.query(
            TableName=self._table,
            KeyConditionExpression="pk = :pk",
            ExpressionAttributeValues={":pk": to_attr(f"JOURNEYS#{city}")},
            ScanIndexForward=False,
            Limit=limit,
        )
        return [_plain(from_item(i)) for i in page.get("Items", [])]

    def total(self, scope: str) -> dict[str, Any]:
        item = self._db.get_item(
            TableName=self._table, Key=to_item({"pk": scope, "sk": "TOTAL"})
        ).get("Item")
        return _plain(from_item(item)) if item else {}
