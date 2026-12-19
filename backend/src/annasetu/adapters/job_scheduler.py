"""Job timers as one-time EventBridge Scheduler schedules (ADR 0005, after ADR 0004).

One schedule group for Jobs; each schedule invokes the job-timer Lambda with a
JSON payload whose `kind` says what to do (Volunteer re-alert, Hand-over
reminder, Site Outcome reminder). Schedules delete themselves after running;
every handler re-checks state before acting.
"""

import json
from datetime import UTC, datetime
from typing import Any, Protocol

from botocore.exceptions import ClientError


class JobScheduler(Protocol):
    def schedule(self, name: str, at: datetime, payload: dict[str, Any]) -> None: ...

    def cancel(self, name: str) -> None: ...


class EventBridgeJobScheduler:
    def __init__(self, client: Any, *, group: str, target_arn: str, role_arn: str) -> None:
        self._client, self._group = client, group
        self._target, self._role = target_arn, role_arn

    def schedule(self, name: str, at: datetime, payload: dict[str, Any]) -> None:
        self.cancel(name)  # replace an older timer of the same name
        self._client.create_schedule(
            Name=name,
            GroupName=self._group,
            ScheduleExpression=f"at({at.astimezone(UTC):%Y-%m-%dT%H:%M:%S})",
            ScheduleExpressionTimezone="UTC",
            FlexibleTimeWindow={"Mode": "OFF"},
            ActionAfterCompletion="DELETE",
            Target={"Arn": self._target, "RoleArn": self._role, "Input": json.dumps(payload)},
        )

    def cancel(self, name: str) -> None:
        try:
            self._client.delete_schedule(Name=name, GroupName=self._group)
        except ClientError as e:
            if e.response["Error"]["Code"] != "ResourceNotFoundException":
                raise


class NoJobScheduler:
    """Local runs without Scheduler env: timers are skipped."""

    def schedule(self, name: str, at: datetime, payload: dict[str, Any]) -> None:
        return None

    def cancel(self, name: str) -> None:
        return None
