"""EventsStack: domain events bus, dead-letter queue and its alarm (D84, ADR 0001)."""

from collections.abc import Sequence

from aws_cdk import Duration, Stack
from aws_cdk import aws_cloudwatch as cloudwatch
from aws_cdk import aws_events as events
from aws_cdk import aws_events_targets as targets
from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_sqs as sqs
from constructs import Construct

from annasetu_infra.settings import Settings

EVENT_SOURCE = "annasetu"


class EventsStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, *, settings: Settings, **kwargs):
        super().__init__(scope, construct_id, **kwargs)

        self.bus = events.EventBus(
            self, "DomainBus", event_bus_name=f"annasetu-domain-{settings.stage}"
        )

        # Holds events that could not be published (publisher fallback) or delivered
        # to a consumer (rule target DLQ). Kept 14 days for replay.
        self.dead_letters = sqs.Queue(
            self,
            "DomainDeadLetters",
            retention_period=Duration.days(14),
            encryption=sqs.QueueEncryption.SQS_MANAGED,
            enforce_ssl=True,
        )

        # Rules live in their consumer's stack (no cross-stack cycle), so allow any
        # rule on this bus to dead-letter here instead of a per-rule policy.
        self.dead_letters.add_to_resource_policy(
            iam.PolicyStatement(
                principals=[iam.ServicePrincipal("events.amazonaws.com")],
                actions=["sqs:SendMessage"],
                resources=[self.dead_letters.queue_arn],
                conditions={
                    "ArnLike": {
                        "aws:SourceArn": self.format_arn(
                            service="events",
                            resource="rule",
                            resource_name=f"{self.bus.event_bus_name}/*",
                        )
                    }
                },
            )
        )

        self.dead_letter_alarm = cloudwatch.Alarm(
            self,
            "DomainDeadLettersAlarm",
            alarm_description="Domain events in the dead-letter queue: an event was not delivered.",
            metric=self.dead_letters.metric_approximate_number_of_messages_visible(
                period=Duration.minutes(1)
            ),
            threshold=1,
            evaluation_periods=1,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
        )

    def subscribe(
        self, construct_id: str, consumer: lambda_.IFunction, detail_types: Sequence[str]
    ) -> events.Rule:
        """Route these domain event types to a consumer; failed deliveries go to the DLQ.

        Consumers must be idempotent on the event id (`annasetu.adapters.idempotency`).
        """
        rule = events.Rule(
            Stack.of(consumer),
            construct_id,
            event_bus=self.bus,
            event_pattern=events.EventPattern(
                source=[EVENT_SOURCE], detail_type=list(detail_types)
            ),
        )
        rule.add_target(
            targets.LambdaFunction(consumer, retry_attempts=8, max_event_age=Duration.hours(2))
        )
        # Set the DLQ on the raw resource: the L2 option would add a per-rule policy
        # to the queue in this stack, a cross-stack cycle. The bus-wide queue
        # policy above already allows it.
        cfn_rule = rule.node.default_child
        cfn_rule.add_property_override(
            "Targets.0.DeadLetterConfig.Arn", self.dead_letters.queue_arn
        )
        return rule
