"""Read a Listing item collection from the `core` table (data-model §3.1).

`LST#<listingId>` holds `META` (the Listing) and `DISH#<dishId>` items, plus
Shares, Jobs and voice turns that food safety does not need.
"""

from dataclasses import dataclass, field
from typing import Any

from annasetu.adapters.dynamo_codec import from_item, to_attr

META = "META"


def listing_key(listing_id: str) -> dict[str, str]:
    return {"pk": f"LST#{listing_id}", "sk": META}


@dataclass(frozen=True)
class ListingRecord:
    listing_id: str
    meta: dict[str, Any]
    dishes: list[dict[str, Any]] = field(default_factory=list)

    @property
    def version(self) -> int:
        return int(self.meta["version"])


class ListingStore:
    def __init__(self, dynamodb_client: Any, *, core_table: str) -> None:
        self._db = dynamodb_client
        self._table = core_table

    def load(self, listing_id: str) -> ListingRecord | None:
        meta: dict[str, Any] | None = None
        dishes: list[dict[str, Any]] = []
        params: dict[str, Any] = {
            "TableName": self._table,
            "KeyConditionExpression": "pk = :pk",
            "ExpressionAttributeValues": {":pk": to_attr(f"LST#{listing_id}")},
            "ConsistentRead": True,
        }
        while True:
            page = self._db.query(**params)
            for raw in page.get("Items", []):
                item = from_item(raw)
                if item["sk"] == META:
                    meta = item
                elif item["sk"].startswith("DISH#"):
                    dishes.append(item)
            if "LastEvaluatedKey" not in page:
                break
            params["ExclusiveStartKey"] = page["LastEvaluatedKey"]
        if meta is None:
            return None
        return ListingRecord(listing_id=listing_id, meta=meta, dishes=dishes)
