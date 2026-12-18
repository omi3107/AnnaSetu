"""Read a Listing item collection from the `core` table (data-model §3.1).

`LST#<listingId>` holds `META` (the Listing) and `DISH#<dishId>` items, plus
Shares, Jobs and voice turns that food safety does not need.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from botocore.exceptions import ClientError

from annasetu.adapters.dynamo_codec import from_item, to_attr, to_item
from annasetu.adapters.unit_of_work import ConflictError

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

    def get(self, key: Mapping[str, str]) -> dict[str, Any] | None:
        """One item by key (e.g. an `IDEM#` record), or None."""
        item = self._db.get_item(
            TableName=self._table, Key=to_item(dict(key)), ConsistentRead=True
        ).get("Item")
        return from_item(item) if item else None

    def save_draft(
        self,
        record: ListingRecord,
        *,
        set_fields: Mapping[str, Any],
        remove: Sequence[str] = (),
        dishes: Sequence[Mapping[str, Any]] | None = None,
    ) -> None:
        """Save a Donor's edit to a DRAFT in one transaction (optimistic lock on `version`).

        Draft edits are private working state: they are not audited (D96); the
        Audit Log gets the confirmed Listing. `dishes` replaces every Dish item.
        """
        names = {"#v": "version", "#st": "state"}
        values: dict[str, Any] = {
            ":v": to_attr(record.version),
            ":one": to_attr(1),
            ":draft": to_attr("DRAFT"),
        }
        sets = ["#v = #v + :one"]
        for i, (attr, value) in enumerate(set_fields.items()):
            names[f"#s{i}"] = attr
            values[f":s{i}"] = to_attr(value)
            sets.append(f"#s{i} = :s{i}")
        expression = "SET " + ", ".join(sets)
        if remove:
            for i, attr in enumerate(remove):
                names[f"#r{i}"] = attr
            expression += " REMOVE " + ", ".join(f"#r{i}" for i in range(len(remove)))
        items: list[dict[str, Any]] = [
            {
                "Update": {
                    "TableName": self._table,
                    "Key": to_item(listing_key(record.listing_id)),
                    "UpdateExpression": expression,
                    "ConditionExpression": "#v = :v AND #st = :draft",
                    "ExpressionAttributeNames": names,
                    "ExpressionAttributeValues": values,
                }
            }
        ]
        if dishes is not None:
            pk = f"LST#{record.listing_id}"
            kept = {f"DISH#{d['dishId']}" for d in dishes}  # Puts overwrite these
            items += [
                {"Delete": {"TableName": self._table, "Key": to_item({"pk": pk, "sk": d["sk"]})}}
                for d in record.dishes
                if d["sk"] not in kept
            ]
            items += [
                {
                    "Put": {
                        "TableName": self._table,
                        "Item": to_item({**d, "pk": pk, "sk": f"DISH#{d['dishId']}"}),
                    }
                }
                for d in dishes
            ]
        try:
            self._db.transact_write_items(TransactItems=items)
        except ClientError as e:
            if e.response["Error"]["Code"] in (
                "TransactionCanceledException",
                "TransactionConflictException",
            ):
                raise ConflictError("Draft changed meanwhile; nothing was saved") from e
            raise
