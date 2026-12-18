"""Offer timers as one-time EventBridge Scheduler schedules (ADR 0004).

Per Share: `offer-<shareId>-REMIND` at half the Reply Window and
`offer-<shareId>-TIMEOUT` at `replyBy`. Each invokes the offer-timer Lambda
with `{shareId, listingId, kind, replyBy}` and deletes itself afterwards.
"""

import json
from datetime import UTC, datetime
from typing import Any, Protocol

from botocore.exceptions import ClientError

from annasetu.domain.timefmt import iso_utc

REMIND, TIMEOUT = "REMIND", "TIMEOUT"
OFFER_TIMERS = (REMIND, TIMEOUT)


def offer_schedule_name(share_id: str, kind: str) -> str:
    return f"offer-{share_id}-{kind}"


class OfferScheduler(Protocol):
    def schedule(
        self, share_id: str, listing_id: str, *, remind_at: datetime, reply_by: datetime
    ) -> list[str]: ...

    def cancel(self, share_id: str) -> None: ...


class EventBridgeOfferScheduler:
    def __init__(self, client: Any, *, group: str, target_arn: str, role_arn: str) -> None:
        self._client, self._group = client, group
        self._target, self._role = target_arn, role_arn

    def schedule(
        self, share_id: str, listing_id: str, *, remind_at: datetime, reply_by: datetime
    ) -> list[str]:
        names = []
        for kind, at in ((REMIND, remind_at), (TIMEOUT, reply_by)):
            name = offer_schedule_name(share_id, kind)
            self._delete(name)
            self._client.create_schedule(
                Name=name,
                GroupName=self._group,
                ScheduleExpression=f"at({at.astimezone(UTC):%Y-%m-%dT%H:%M:%S})",
                ScheduleExpressionTimezone="UTC",
                FlexibleTimeWindow={"Mode": "OFF"},
                ActionAfterCompletion="DELETE",
                Target={
                    "Arn": self._target,
                    "RoleArn": self._role,
                    "Input": json.dumps(
                        {
                            "shareId": share_id,
                            "listingId": listing_id,
                            "kind": kind,
                            "replyBy": iso_utc(reply_by),
                        }
                    ),
                },
            )
            names.append(name)
        return names

    def cancel(self, share_id: str) -> None:
        for kind in OFFER_TIMERS:
            self._delete(offer_schedule_name(share_id, kind))

    def _delete(self, name: str) -> None:
        try:
            self._client.delete_schedule(Name=name, GroupName=self._group)
        except ClientError as e:
            if e.response["Error"]["Code"] != "ResourceNotFoundException":
                raise


class NoOfferScheduler:
    """Local runs without Scheduler env: timers are skipped."""

    def schedule(self, share_id, listing_id, *, remind_at, reply_by) -> list[str]:
        return []

    def cancel(self, share_id: str) -> None:
        return None
