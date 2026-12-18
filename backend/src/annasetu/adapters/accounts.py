"""Read a User and their RoleMemberships (data-model §2.1, §3.1: `USER#<id>`)."""

from typing import Any

from annasetu.adapters.dynamo_codec import from_item
from annasetu.domain.permissions import Membership

PROFILE = "PROFILE"


def user_key(user_id: str) -> dict[str, str]:
    return {"pk": f"USER#{user_id}", "sk": PROFILE}


class AccountStore:
    def __init__(self, dynamodb_client: Any, *, core_table: str) -> None:
        self._db = dynamodb_client
        self._table = core_table

    def user(self, user_id: str) -> dict[str, Any] | None:
        item = self._db.get_item(
            TableName=self._table,
            Key={"pk": {"S": f"USER#{user_id}"}, "sk": {"S": PROFILE}},
            ConsistentRead=True,
        ).get("Item")
        return from_item(item) if item else None

    def memberships(self, user_id: str) -> list[Membership]:
        out: list[Membership] = []
        for page in self._db.get_paginator("query").paginate(
            TableName=self._table,
            KeyConditionExpression="pk = :pk AND begins_with(sk, :role)",
            ExpressionAttributeValues={":pk": {"S": f"USER#{user_id}"}, ":role": {"S": "ROLE#"}},
            ConsistentRead=True,
        ):
            for raw in page["Items"]:
                item = from_item(raw)
                _, role, *scope = item["sk"].split("#", 2)
                out.append(
                    Membership(
                        role=role,
                        scope_id=scope[0] if scope else None,
                        status=item.get("status", "ACTIVE"),
                        onboarded_at=item.get("onboardedAt"),
                    )
                )
        return out

    def donor(self, donor_id: str) -> dict[str, Any] | None:
        """Donor profile (`DONOR#<id>` / `PROFILE`)."""
        item = self._db.get_item(
            TableName=self._table,
            Key={"pk": {"S": f"DONOR#{donor_id}"}, "sk": {"S": PROFILE}},
            ConsistentRead=True,
        ).get("Item")
        return from_item(item) if item else None

    def get(self, key: dict[str, str]) -> dict[str, Any] | None:
        """Any core item by key (RoleMembership, VolunteerProfile, …)."""
        item = self._db.get_item(
            TableName=self._table,
            Key={k: {"S": v} for k, v in key.items()},
            ConsistentRead=True,
        ).get("Item")
        return from_item(item) if item else None

    def profiles(self, kind: str) -> list[dict[str, Any]]:
        """All `DONOR#…` or `ORG#…` PROFILE items. A scan: fine for the demo's tens of
        rows (Platform Admin only); production would add a status index (D98)."""
        out: list[dict[str, Any]] = []
        for page in self._db.get_paginator("scan").paginate(
            TableName=self._table,
            FilterExpression="begins_with(pk, :p) AND sk = :s",
            ExpressionAttributeValues={":p": {"S": f"{kind}#"}, ":s": {"S": PROFILE}},
        ):
            out += [from_item(i) for i in page["Items"]]
        return out

    def site_org(self, site_id: str) -> str | None:
        """The Organization a Site belongs to (GSI7 `ENTITY#<siteId>`)."""
        items = self._db.query(
            TableName=self._table,
            IndexName="GSI7",
            KeyConditionExpression="gsi7pk = :pk",
            ExpressionAttributeValues={":pk": {"S": f"ENTITY#{site_id}"}},
            Limit=1,
        )["Items"]
        return from_item(items[0]).get("orgId") if items else None
