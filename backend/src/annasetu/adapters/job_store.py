"""Reads for Jobs from the `core` table (data-model §3.1).

Jobs live in the Listing's item collection (`LST#id / JOB#id`). Open Shares of
an Organization come from the sparse GSI4, a Volunteer's Jobs from GSI3, the
VolunteerProfile from `ORG#id / VOL#userId`.
"""

from typing import Any

from annasetu.adapters.dynamo_codec import to_attr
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

    def site(self, site_id: str) -> dict[str, Any] | None:
        return self.entity(site_id)

    def available_volunteer_ids(self, org_id: str) -> list[str]:
        keys = self._index_keys("GSI5", f"ORG#{org_id}#AVAILABLE")
        return sorted(k["sk"].removeprefix("VOL#") for k in keys)
