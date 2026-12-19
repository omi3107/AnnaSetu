"""WebSocket Connections and Subscriptions in the `connections` table (ADR 0002)."""

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from annasetu.domain.roles import ActiveRole

CONNECTION_TTL_S = 24 * 3600


def subject_key(*, listing_id: str | None = None, job_id: str | None = None) -> str:
    """`LST#<id>` or `JOB#<id>`: what a Subscription is for."""
    if bool(listing_id) == bool(job_id):
        raise ValueError("give exactly one of listing_id, job_id")
    return f"LST#{listing_id}" if listing_id else f"JOB#{job_id}"


@dataclass(frozen=True)
class Connection:
    connection_id: str
    role: ActiveRole


class ConnectionStore:
    def __init__(
        self, dynamodb_client: Any, *, table: str, clock: Callable[[], float] = time.time
    ) -> None:
        self._db = dynamodb_client
        self._table = table
        self._clock = clock

    def _ttl(self) -> dict[str, str]:
        return {"N": str(int(self._clock()) + CONNECTION_TTL_S)}

    def save(self, connection_id: str, role: ActiveRole) -> None:
        item = {
            "pk": {"S": f"CONN#{connection_id}"},
            "sk": {"S": "META"},
            "connectionId": {"S": connection_id},
            "userId": {"S": role.user_id},
            "role": {"S": role.role},
            "connectedAt": {"N": str(int(self._clock()))},
            "ttl": self._ttl(),
        }
        if role.scope_id:
            item["scopeId"] = {"S": role.scope_id}
        self._db.put_item(TableName=self._table, Item=item)

    def subscribe(self, connection_id: str, subject: str) -> None:
        self._db.put_item(
            TableName=self._table,
            Item={
                "pk": {"S": f"SUB#{subject}"},
                "sk": {"S": f"CONN#{connection_id}"},
                "connectionId": {"S": connection_id},
                "ttl": self._ttl(),
            },
        )

    def unsubscribe(self, connection_id: str, subject: str) -> None:
        self._db.delete_item(
            TableName=self._table,
            Key={"pk": {"S": f"SUB#{subject}"}, "sk": {"S": f"CONN#{connection_id}"}},
        )

    def subscribers(self, subject: str) -> list[str]:
        """Connection ids subscribed to a subject (expired rows filtered out)."""
        now = int(self._clock())
        ids = []
        for page in self._db.get_paginator("query").paginate(
            TableName=self._table,
            KeyConditionExpression="pk = :pk",
            ExpressionAttributeValues={":pk": {"S": f"SUB#{subject}"}},
        ):
            for item in page["Items"]:
                if int(item.get("ttl", {"N": "0"})["N"]) > now:
                    ids.append(item["connectionId"]["S"])
        return ids

    def user_connections(self, user_id: str) -> list[str]:
        """A user's open Connection ids (`byUser` GSI; gone ones are removed on send)."""
        ids = []
        for page in self._db.get_paginator("query").paginate(
            TableName=self._table,
            IndexName="byUser",
            KeyConditionExpression="userId = :u",
            ExpressionAttributeValues={":u": {"S": user_id}},
        ):
            ids += [i["connectionId"]["S"] for i in page["Items"]]
        return ids

    def remove(self, connection_id: str) -> int:
        """Delete a Connection and all its Subscriptions. Returns rows deleted."""
        keys = []
        for page in self._db.get_paginator("query").paginate(
            TableName=self._table,
            IndexName="byConnection",
            KeyConditionExpression="connectionId = :c",
            ExpressionAttributeValues={":c": {"S": connection_id}},
        ):
            keys += [{"pk": i["pk"], "sk": i["sk"]} for i in page["Items"]]
        for start in range(0, len(keys), 25):
            requests = [{"DeleteRequest": {"Key": k}} for k in keys[start : start + 25]]
            pending = {self._table: requests}
            while pending:
                pending = self._db.batch_write_item(RequestItems=pending).get(
                    "UnprocessedItems", {}
                )
        return len(keys)
