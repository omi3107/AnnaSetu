"""EventBridge Scheduler adapter for clock alerts (moto)."""

import json
from datetime import UTC, datetime

import boto3
import pytest

from annasetu.adapters.clock_scheduler import EventBridgeClockScheduler
from annasetu.domain.clock import ClockAlert

SAFE_UNTIL = datetime(2026, 12, 19, 17, 0, tzinfo=UTC)


@pytest.fixture
def client(aws):
    c = boto3.client("scheduler", region_name=aws)
    c.create_schedule_group(Name="clock")
    return c


@pytest.fixture
def scheduler(client):
    return EventBridgeClockScheduler(
        client,
        group="clock",
        target_arn="arn:aws:lambda:ap-south-1:123456789012:function:clock-alert",
        role_arn="arn:aws:iam::123456789012:role/scheduler",
    )


def names(client):
    return sorted(s["Name"] for s in client.list_schedules(GroupName="clock")["Schedules"])


def test_creates_one_time_schedules_with_payload(client, scheduler):
    alerts = [
        ClockAlert("CLOCK_15", datetime(2026, 12, 19, 16, 45, tzinfo=UTC)),
        ClockAlert("CLOCK_PASSED", SAFE_UNTIL),
    ]
    created = scheduler.schedule("L1", alerts, SAFE_UNTIL)

    assert created == ["clock-L1-CLOCK_15", "clock-L1-CLOCK_PASSED"]
    s = client.get_schedule(Name="clock-L1-CLOCK_15", GroupName="clock")
    assert s["ScheduleExpression"] == "at(2026-12-19T16:45:00)"
    assert s["ActionAfterCompletion"] == "DELETE"
    assert json.loads(s["Target"]["Input"]) == {
        "listingId": "L1",
        "kind": "CLOCK_15",
        "safeUntil": "2026-12-19T17:00:00.000Z",
    }


def test_scheduling_again_replaces_and_cancel_removes_all(client, scheduler):
    scheduler.schedule("L1", [ClockAlert("CLOCK_PASSED", SAFE_UNTIL)], SAFE_UNTIL)
    scheduler.schedule("L1", [ClockAlert("CLOCK_PASSED", SAFE_UNTIL)], SAFE_UNTIL)
    assert names(client) == ["clock-L1-CLOCK_PASSED"]

    scheduler.cancel("L1")
    scheduler.cancel("L1")  # nothing left: still fine
    assert names(client) == []
