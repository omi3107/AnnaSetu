"""Least-privilege grants for handler Lambdas. Each also sets the env vars the
backend's `annasetu.adapters.wiring` reads."""

from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as lambda_

from annasetu_infra.stacks.data_stack import DataStack
from annasetu_infra.stacks.events_stack import EventsStack

# Never granted on the audit table to any handler (append-only, D80).
AUDIT_FORBIDDEN_ACTIONS = (
    "dynamodb:UpdateItem",
    "dynamodb:DeleteItem",
    "dynamodb:BatchWriteItem",
    "dynamodb:PartiQLUpdate",
    "dynamodb:PartiQLDelete",
    "dynamodb:DeleteTable",
    "dynamodb:UpdateTable",
)


def grant_audit_append(fn: lambda_.Function, data: DataStack) -> None:
    """PutItem only: entries can be added, never changed or removed."""
    fn.add_to_role_policy(
        iam.PolicyStatement(actions=["dynamodb:PutItem"], resources=[data.audit.table_arn])
    )
    fn.add_environment("AUDIT_TABLE", data.audit.table_name)


def grant_publish_events(fn: lambda_.Function, domain_events: EventsStack) -> None:
    """Put events on the domain bus; dead-letter to the DLQ when that fails."""
    domain_events.bus.grant_put_events_to(fn)
    domain_events.dead_letters.grant_send_messages(fn)
    fn.add_environment("EVENT_BUS_NAME", domain_events.bus.event_bus_name)
    fn.add_environment("EVENT_DLQ_URL", domain_events.dead_letters.queue_url)


def grant_state_changes(fn: lambda_.Function, data: DataStack, domain_events: EventsStack) -> None:
    """Everything `wiring.unit_of_work()` needs: core read/write, audit append, publish."""
    data.core.grant_read_write_data(fn)
    fn.add_environment("CORE_TABLE", data.core.table_name)
    grant_audit_append(fn, data)
    grant_publish_events(fn, domain_events)


def grant_event_consumer(fn: lambda_.Function, data: DataStack) -> None:
    """Idempotency claims (put/delete `EVT#` items) in core."""
    data.core.grant(fn, "dynamodb:PutItem", "dynamodb:DeleteItem")
    fn.add_environment("CORE_TABLE", data.core.table_name)


def grant_media(
    fn: lambda_.Function, data: DataStack, *, put: bool = False, read: bool = False
) -> None:
    """Media bucket access (`wiring.media_store()`): `put` to presign uploads, `read` for
    size checks (HeadObject needs GetObject)."""
    if put:
        data.media.grant_put(fn)
    if read:
        data.media.grant_read(fn)
    fn.add_environment("MEDIA_BUCKET", data.media.bucket_name)


def grant_spend_meter(fn: lambda_.Function, data: DataStack) -> None:
    """Credit guard counters (D110): UpdateItem on core-table `SPEND#…` items only."""
    fn.add_to_role_policy(
        iam.PolicyStatement(
            actions=["dynamodb:UpdateItem"],
            resources=[data.core.table_arn],
            conditions={"ForAllValues:StringLike": {"dynamodb:LeadingKeys": ["SPEND#*"]}},
        )
    )
    fn.add_environment("CORE_TABLE", data.core.table_name)
