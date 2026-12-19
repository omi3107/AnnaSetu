"""Reads for matching and Offers from the `core` table (data-model §3.1, §3.3).

Sites by city (GSI6), Organization status, Headcounts (`SITE#id / HC#date#ms`),
Available Volunteers (GSI5), a Listing's Shares, a Share by id (GSI7) and a
Site's Offers by state (GSI2). GSIs are keys-only, so items are fetched by key.
"""

from collections.abc import Iterable, Mapping
from typing import Any

from annasetu.adapters.dynamo_codec import from_item, to_attr, to_item


def share_key(listing_id: str, share_id: str) -> dict[str, str]:
    return {"pk": f"LST#{listing_id}", "sk": f"SHARE#{share_id}"}


class MatchingStore:
    def __init__(self, dynamodb_client: Any, *, core_table: str) -> None:
        self._db = dynamodb_client
        self._table = core_table

    def _query(self, **params: Any) -> list[dict[str, Any]]:
        items, params = [], {"TableName": self._table, **params}
        while True:
            page = self._db.query(**params)
            items += [from_item(i) for i in page.get("Items", [])]
            if "LastEvaluatedKey" not in page:
                return items
            params["ExclusiveStartKey"] = page["LastEvaluatedKey"]

    def _batch_get(self, keys: Iterable[Mapping[str, str]]) -> list[dict[str, Any]]:
        pending = [to_item(dict(k)) for k in {(k["pk"], k["sk"]): k for k in keys}.values()]
        found: list[dict[str, Any]] = []
        while pending:
            chunk, pending = pending[:100], pending[100:]
            request = {self._table: {"Keys": chunk, "ConsistentRead": True}}
            while request:
                out = self._db.batch_get_item(RequestItems=request)
                found += [from_item(i) for i in out["Responses"].get(self._table, [])]
                request = out.get("UnprocessedKeys") or {}
        return found

    def _index_keys(self, index: str, pk: str, sk_prefix: str | None = None) -> list[dict]:
        n = index[-1]
        cond, values = f"gsi{n}pk = :pk", {":pk": to_attr(pk)}
        if sk_prefix:
            cond += f" AND begins_with(gsi{n}sk, :sk)"
            values[":sk"] = to_attr(sk_prefix)
        rows = self._query(
            IndexName=index, KeyConditionExpression=cond, ExpressionAttributeValues=values
        )
        return [{"pk": r["pk"], "sk": r["sk"]} for r in rows]

    def get(self, key: Mapping[str, str]) -> dict[str, Any] | None:
        item = self._db.get_item(
            TableName=self._table, Key=to_item(dict(key)), ConsistentRead=True
        ).get("Item")
        return from_item(item) if item else None

    def sites(self, city: str) -> list[dict[str, Any]]:
        keys = self._index_keys("GSI6", f"CITY#{city}#SITES")
        return sorted(self._batch_get(keys), key=lambda s: s["siteId"])

    def org_statuses(self, org_ids: Iterable[str]) -> dict[str, str]:
        orgs = self._batch_get({"pk": f"ORG#{o}", "sk": "PROFILE"} for o in set(org_ids))
        return {o["orgId"]: o.get("verificationStatus", "PENDING") for o in orgs}

    def headcounts(self, site_id: str, since_date: str) -> list[dict[str, Any]]:
        """Headcount items from `since_date` (ISO date) on (only `HC#…`: other items such
        as reminder markers share the partition)."""
        return self._query(
            KeyConditionExpression="pk = :pk AND sk BETWEEN :since AND :end",
            ExpressionAttributeValues={
                ":pk": to_attr(f"SITE#{site_id}"),
                ":since": to_attr(f"HC#{since_date}"),
                ":end": to_attr("HC#~"),
            },
        )

    def available_volunteers(self, org_id: str) -> int:
        return len(self._index_keys("GSI5", f"ORG#{org_id}#AVAILABLE"))

    def shares(self, listing_id: str) -> list[dict[str, Any]]:
        return self._query(
            KeyConditionExpression="pk = :pk AND begins_with(sk, :sk)",
            ExpressionAttributeValues={
                ":pk": to_attr(f"LST#{listing_id}"),
                ":sk": to_attr("SHARE#"),
            },
            ConsistentRead=True,
        )

    def entity(self, entity_id: str) -> dict[str, Any] | None:
        """A Share, Job or Site by id alone (GSI7)."""
        keys = self._index_keys("GSI7", f"ENTITY#{entity_id}")
        return self.get(keys[0]) if keys else None

    def site_shares(self, site_id: str, state: str) -> list[dict[str, Any]]:
        keys = self._index_keys("GSI2", f"SITE#{site_id}", f"SHARE#{state}#")
        found = [s for s in self._batch_get(keys) if s.get("state") == state]
        return sorted(found, key=lambda s: s.get("offeredAt", ""))
