"""Build adapters from the Lambda environment (names set by infra `grants.py`)."""

import functools
import os
from typing import Any

import boto3

from annasetu.adapters.event_publisher import EventBridgePublisher
from annasetu.adapters.idempotency import IdempotencyStore
from annasetu.adapters.unit_of_work import UnitOfWork


def env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"Missing environment variable {name} (see infra grants.py)")
    return value


@functools.cache
def client(service: str) -> Any:
    """One boto3 client per service per Lambda container (reused across invocations)."""
    return boto3.client(service)


def event_publisher() -> EventBridgePublisher:
    return EventBridgePublisher(
        client("events"),
        client("sqs"),
        bus_name=env("EVENT_BUS_NAME"),
        dead_letter_url=env("EVENT_DLQ_URL"),
    )


def unit_of_work() -> UnitOfWork:
    return UnitOfWork(
        client("dynamodb"),
        core_table=env("CORE_TABLE"),
        audit_table=env("AUDIT_TABLE"),
        publisher=event_publisher(),
    )


def idempotency_store() -> IdempotencyStore:
    return IdempotencyStore(client("dynamodb"), table=env("CORE_TABLE"))
