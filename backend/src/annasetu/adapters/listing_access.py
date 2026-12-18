"""Load the small Listing view the watch rules need (data-model §3.1)."""

from typing import Any

from annasetu.adapters.dynamo_codec import from_item
from annasetu.domain.access import JobRef, ListingView, ShareRef


class ListingAccessReader:
    def __init__(self, dynamodb_client: Any, *, table: str) -> None:
        self._db = dynamodb_client
        self._table = table

    def listing(self, listing_id: str) -> ListingView | None:
        items = []
        for page in self._db.get_paginator("query").paginate(
            TableName=self._table,
            KeyConditionExpression="pk = :pk",
            ExpressionAttributeValues={":pk": {"S": f"LST#{listing_id}"}},
            ProjectionExpression="sk, donorId, shareId, jobId, siteId, orgId, volunteerId",
        ):
            items += [from_item(i) for i in page["Items"]]
        meta = next((i for i in items if i["sk"] == "META"), None)
        if meta is None:
            return None
        return ListingView(
            listing_id=listing_id,
            donor_id=meta["donorId"],
            shares=tuple(
                ShareRef(share_id=i["shareId"], site_id=i["siteId"], org_id=i.get("orgId"))
                for i in items
                if i["sk"].startswith("SHARE#")
            ),
            jobs=tuple(_job(i) for i in items if i["sk"].startswith("JOB#")),
        )

    def job(self, job_id: str) -> tuple[JobRef, ListingView] | None:
        """Find a Job by id alone (GSI7), with its Listing."""
        found = self._db.query(
            TableName=self._table,
            IndexName="GSI7",
            KeyConditionExpression="gsi7pk = :pk AND gsi7sk = :sk",
            ExpressionAttributeValues={":pk": {"S": f"ENTITY#{job_id}"}, ":sk": {"S": "META"}},
        )["Items"]
        if not found:
            return None
        item = from_item(found[0])
        if not item["sk"].startswith("JOB#"):
            return None
        listing = self.listing(item["pk"].removeprefix("LST#"))
        if listing is None:
            return None
        return _job(item), listing


def _job(item: dict[str, Any]) -> JobRef:
    return JobRef(
        job_id=item["jobId"],
        site_id=item["siteId"],
        org_id=item["orgId"],
        volunteer_id=item.get("volunteerId"),
    )
