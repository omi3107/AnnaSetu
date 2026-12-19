"""Reads for Jobs from the `core` table (data-model §3.1).

Jobs live in the Listing's item collection (`LST#id / JOB#id`). Open Shares of
an Organization come from the sparse GSI4, a Volunteer's Jobs from GSI3, the
VolunteerProfile from `ORG#id / VOL#userId`.
"""

from collections.abc import Iterable, Mapping
from typing import Any

from annasetu.adapters.dynamo_codec import to_attr, to_item
from annasetu.adapters.matching_store import MatchingStore


def job_key(listing_id: str, job_id: str) -> dict[str, str]:
    return {"pk": f"LST#{listing_id}", "sk": f"JOB#{job_id}"}


class JobStore(MatchingStore):
    def jobs(self, listing_id: str) -> list[dict[str, Any]]:
        return self._query(
            KeyConditionExpression="pk = :pk AND begins_with(sk, :sk)",
            ExpressionAttributeValues={
                ":pk": to_attr(f"LST#{listing_id}"),
                ":sk": to_attr("JOB#"),
            },
            ConsistentRead=True,
        )

    def job(self, job_id: str) -> dict[str, Any] | None:
        found = self.entity(job_id)
        return found if found and str(found.get("sk", "")).startswith("JOB#") else None

    def open_shares(self, org_id: str) -> list[dict[str, Any]]:
        keys = self._index_keys("GSI4", f"ORG#{org_id}#OPENSHARES")
        found = [s for s in self._batch_get(keys) if int(s.get("platesUnclaimed") or 0) > 0]
        return sorted(found, key=lambda s: s.get("gsi4sk", ""))

    def volunteer_jobs(self, user_id: str) -> list[dict[str, Any]]:
        keys = self._index_keys("GSI3", f"VOL#{user_id}", "JOB#")
        return sorted(self._batch_get(keys), key=lambda j: j.get("assignedAt", ""), reverse=True)

    def volunteer(self, org_id: str, user_id: str) -> dict[str, Any] | None:
        return self.get({"pk": f"ORG#{org_id}", "sk": f"VOL#{user_id}"})

    def org_volunteers(self, org_id: str) -> list[dict[str, Any]]:
        """VolunteerProfiles of an Organization (`ORG#id / VOL#user`)."""
        rows = self._query(
            KeyConditionExpression="pk = :pk AND begins_with(sk, :sk)",
            ExpressionAttributeValues={":pk": to_attr(f"ORG#{org_id}"), ":sk": to_attr("VOL#")},
        )
        return sorted(rows, key=lambda v: v["sk"])

    def org_sites(self, org_id: str) -> list[dict[str, Any]]:
        rows = self._query(
            KeyConditionExpression="pk = :pk AND begins_with(sk, :sk)",
            ExpressionAttributeValues={":pk": to_attr(f"ORG#{org_id}"), ":sk": to_attr("SITE#")},
        )
        return sorted(rows, key=lambda s: s["siteId"])

    def active_site_jobs(self, site_id: str, states: Iterable[str]) -> list[dict[str, Any]]:
        """Jobs to a Site in the given states (GSI2 `JOB#<state>#…`), oldest first."""
        keys = [
            k for st in states for k in self._index_keys("GSI2", f"SITE#{site_id}", f"JOB#{st}#")
        ]
        return sorted(self._batch_get(keys), key=lambda j: j.get("assignedAt", ""))

    def site(self, site_id: str) -> dict[str, Any] | None:
        return self.entity(site_id)

    def available_volunteer_ids(self, org_id: str) -> list[str]:
        keys = self._index_keys("GSI5", f"ORG#{org_id}#AVAILABLE")
        return sorted(k["sk"].removeprefix("VOL#") for k in keys)

    def site_jobs(self, site_id: str) -> list[dict[str, Any]]:
        keys = self._index_keys("GSI2", f"SITE#{site_id}", "JOB#")
        return sorted(self._batch_get(keys), key=lambda j: j.get("assignedAt", ""), reverse=True)

    def donor_listings(self, donor_id: str) -> list[dict[str, Any]]:
        """A Donor's Listings (GSI1), any state; the caller filters and sorts."""
        return self._batch_get(self._index_keys("GSI1", f"DONOR#{donor_id}", "LST#"))

    def set_fields(self, key: Mapping[str, str], fields: Mapping[str, Any]) -> None:
        """Non-state fields (latest position, Expected Arrival): no version bump, no Audit."""
        names = {f"#f{i}": k for i, k in enumerate(fields)}
        values = {f":v{i}": v for i, v in enumerate(fields.values())}
        self._db.update_item(
            TableName=self._table,
            Key=to_item(dict(key)),
            UpdateExpression="SET " + ", ".join(f"#f{i} = :v{i}" for i in range(len(fields))),
            ConditionExpression="attribute_exists(pk)",
            ExpressionAttributeNames=names,
            ExpressionAttributeValues=to_item(values),
        )
