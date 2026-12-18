"""Save a state change and its Audit entry together, then publish domain events.

Every feature uses this for state changes (D80, D84):

    uow.commit(
        changes=[Update(key=share_key, set={"state": "ACCEPTED"}, expected_version=3,
                        expect={"state": "OFFERED"})],
        audit=[AuditEntry.create(...)],
        events=[DomainEvent.create(type="ShareAccepted", ...)],
    )

The changes and audit entries go in one DynamoDB transaction: all are saved or
none. Events are published only after the commit; a publish failure is retried
and dead-lettered by the publisher and never undoes or fails the saved change.
"""

import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

from botocore.exceptions import ClientError

from annasetu.adapters.audit_items import audit_item
from annasetu.adapters.dynamo_codec import to_attr, to_item
from annasetu.domain.audit import AuditEntry
from annasetu.domain.events import DomainEvent

log = logging.getLogger(__name__)

MAX_TRANSACTION_ITEMS = 100


class ConflictError(Exception):
    """The item changed meanwhile (version/state check failed or a concurrent
    transaction won). Maps to `409` (api.md §1); nothing was saved."""

    def __init__(self, message: str, reasons: Sequence[str] = ()):
        super().__init__(message)
        self.reasons = list(reasons)


class EventPublisher(Protocol):
    def publish(self, events: Sequence[DomainEvent]) -> Any: ...


@dataclass(frozen=True)
class Create:
    """A new item; fails if the key already exists. Starts at `version` 1."""

    key: Mapping[str, str]
    item: Mapping[str, Any]


@dataclass(frozen=True)
class Update:
    """Change an existing item with optimistic locking.

    `expected_version` must match the stored `version` (then +1); `expect` adds
    equality checks, e.g. `{"state": "OFFERED"}` for first-accept-wins (D75).
    `remove` drops attributes, e.g. a sparse GSI key that no longer applies.
    """

    key: Mapping[str, str]
    expected_version: int
    set: Mapping[str, Any] = field(default_factory=dict)
    expect: Mapping[str, Any] = field(default_factory=dict)
    remove: Sequence[str] = ()


StateChange = Create | Update


@dataclass(frozen=True)
class CommitResult:
    publish: Any = None


class UnitOfWork:
    def __init__(
        self,
        dynamodb_client: Any,
        *,
        core_table: str,
        audit_table: str,
        publisher: EventPublisher,
    ) -> None:
        self._db = dynamodb_client
        self._core = core_table
        self._audit = audit_table
        self._publisher = publisher

    def commit(
        self,
        *,
        changes: Sequence[StateChange],
        audit: Sequence[AuditEntry],
        events: Sequence[DomainEvent] = (),
    ) -> CommitResult:
        if not changes:
            raise ValueError("commit needs at least one state change")
        if not audit:
            raise ValueError("every state change needs an Audit entry (D80)")
        items = [self._change(c) for c in changes] + [self._audit_put(a) for a in audit]
        if len(items) > MAX_TRANSACTION_ITEMS:
            raise ValueError(f"a transaction holds at most {MAX_TRANSACTION_ITEMS} items")

        try:
            self._db.transact_write_items(TransactItems=items)
        except ClientError as e:
            if e.response["Error"]["Code"] in (
                "TransactionCanceledException",
                "TransactionConflictException",
            ):
                reasons = [r.get("Code", "None") for r in e.response.get("CancellationReasons", [])]
                raise ConflictError("State changed meanwhile; nothing was saved", reasons) from e
            raise

        if not events:
            return CommitResult()
        try:
            return CommitResult(publish=self._publisher.publish(events))
        except Exception:
            # The change is saved; losing the response would make the client retry it.
            log.exception(
                "Publishing failed after commit",
                extra={"eventIds": [e.event_id for e in events]},
            )
            return CommitResult()

    def _change(self, change: StateChange) -> dict[str, Any]:
        if isinstance(change, Create):
            return {
                "Put": {
                    "TableName": self._core,
                    "Item": to_item({**change.item, **change.key, "version": 1}),
                    "ConditionExpression": "attribute_not_exists(pk)",
                }
            }
        names: dict[str, str] = {"#version": "version"}
        values: dict[str, Any] = {
            ":expectedVersion": to_attr(change.expected_version),
            ":one": to_attr(1),
        }
        sets = ["#version = #version + :one"]
        conditions = ["#version = :expectedVersion"]
        for i, (attr, value) in enumerate(change.set.items()):
            if attr in ("version", *change.key):
                raise ValueError(f"cannot set {attr!r} directly")
            names[f"#s{i}"] = attr
            values[f":s{i}"] = to_attr(value)
            sets.append(f"#s{i} = :s{i}")
        for i, (attr, value) in enumerate(change.expect.items()):
            names[f"#e{i}"] = attr
            values[f":e{i}"] = to_attr(value)
            conditions.append(f"#e{i} = :e{i}")
        expression = "SET " + ", ".join(sets)
        if change.remove:
            for i, attr in enumerate(change.remove):
                names[f"#r{i}"] = attr
            expression += " REMOVE " + ", ".join(f"#r{i}" for i in range(len(change.remove)))
        return {
            "Update": {
                "TableName": self._core,
                "Key": to_item(change.key),
                "UpdateExpression": expression,
                "ConditionExpression": " AND ".join(conditions),
                "ExpressionAttributeNames": names,
                "ExpressionAttributeValues": values,
            }
        }

    def _audit_put(self, entry: AuditEntry) -> dict[str, Any]:
        # Append-only: never overwrite an existing entry.
        return {
            "Put": {
                "TableName": self._audit,
                "Item": to_item(audit_item(entry)),
                "ConditionExpression": "attribute_not_exists(pk)",
            }
        }
