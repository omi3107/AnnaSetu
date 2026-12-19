"""EventBridge Scheduler adapter for Job timers (moto; ADR 0005)."""

import json
from datetime import UTC, datetime

import boto3
import pytest

from annasetu.adapters.job_scheduler import EventBridgeJobScheduler

AT = datetime(2026, 12, 19, 12, 5, tzinfo=UTC)


@pytest.fixture
def client(aws):
    c = boto3.client("scheduler", region_name=aws)
    c.create_schedule_group(Name="jobs")
    return c


@pytest.fixture
def scheduler(client):
    return EventBridgeJobScheduler(
        client,
        group="jobs",
        target_arn="arn:aws:lambda:ap-south-1:123456789012:function:job-timer",
        role_arn="arn:aws:iam::123456789012:role/scheduler",
    )


def test_schedule_replace_and_cancel(client, scheduler):
    scheduler.schedule("alert-S1", AT, {"kind": "ALERT", "shareId": "S1"})
    scheduler.schedule("alert-S1", AT.replace(minute=10), {"kind": "ALERT", "shareId": "S1"})
    s = client.get_schedule(Name="alert-S1", GroupName="jobs")
    assert s["ScheduleExpression"] == "at(2026-12-19T12:10:00)"
    assert s["ActionAfterCompletion"] == "DELETE"
    assert json.loads(s["Target"]["Input"]) == {"kind": "ALERT", "shareId": "S1"}
    scheduler.cancel("alert-S1")
    scheduler.cancel("alert-S1")  # already gone: no error
    assert client.list_schedules(GroupName="jobs")["Schedules"] == []
