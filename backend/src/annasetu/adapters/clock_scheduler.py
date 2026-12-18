"""Spoilage Clock alerts as one-time EventBridge Scheduler schedules (D80, D85).

Each schedule invokes the clock-alert Lambda once with
`{listingId, kind, safeUntil}` and deletes itself afterwards. Names are
deterministic per Listing and kind, so a Listing can store them in the same
transaction that confirms it, and rescheduling replaces them.
"""

import json
import logging
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any, Protocol

from botocore.exceptions import ClientError

from annasetu.domain.clock import KINDS, ClockAlert, schedule_name
from annasetu.domain.timefmt import iso_utc

log = logging.getLogger(__name__)


class ClockScheduler(Protocol):
    def schedule(
        self, listing_id: str, alerts: Sequence[ClockAlert], safe_until: datetime
    ) -> list[str]: ...

    def cancel(self, listing_id: str) -> None: ...


class EventBridgeClockScheduler:
    def __init__(self, client: Any, *, group: str, target_arn: str, role_arn: str) -> None:
        self._client = client
        self._group = group
        self._target = target_arn
        self._role = role_arn

    def schedule(
        self, listing_id: str, alerts: Sequence[ClockAlert], safe_until: datetime
    ) -> list[str]:
        """Create (or replace) one schedule per alert; returns their names."""
        names = []
        for alert in alerts:
            name = schedule_name(listing_id, alert.kind)
            self._delete(name)
            self._client.create_schedule(
                Name=name,
                GroupName=self._group,
                ScheduleExpression=f"at({alert.at.astimezone(UTC):%Y-%m-%dT%H:%M:%S})",
                ScheduleExpressionTimezone="UTC",
                FlexibleTimeWindow={"Mode": "OFF"},
                ActionAfterCompletion="DELETE",
                Target={
                    "Arn": self._target,
                    "RoleArn": self._role,
                    "Input": json.dumps(
                        {
                            "listingId": listing_id,
                            "kind": alert.kind,
                            "safeUntil": iso_utc(safe_until),
                        }
                    ),
                },
            )
            names.append(name)
        return names

    def cancel(self, listing_id: str) -> None:
        """Delete every clock schedule of the Listing (Closed / Withdrawn)."""
        for kind in KINDS:
            self._delete(schedule_name(listing_id, kind))

    def _delete(self, name: str) -> None:
        try:
            self._client.delete_schedule(Name=name, GroupName=self._group)
        except ClientError as e:
            if e.response["Error"]["Code"] != "ResourceNotFoundException":
                raise
