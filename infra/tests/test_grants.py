"""Audited state changes: least privilege and an append-only audit table (ticket 04)."""

import json

import aws_cdk as cdk
from aws_cdk import aws_lambda as lambda_
from aws_cdk.assertions import Template

from annasetu_infra.grants import AUDIT_FORBIDDEN_ACTIONS, grant_event_consumer, grant_state_changes
from annasetu_infra.settings import Settings
from annasetu_infra.stacks.data_stack import DataStack
from annasetu_infra.stacks.events_stack import EventsStack


def _statements(template):
    for policy in template.find_resources("AWS::IAM::Policy").values():
        yield from policy["Properties"]["PolicyDocument"]["Statement"]


def _actions(statement):
    a = statement["Action"]
    return set(a if isinstance(a, list) else [a])


def _build_consumer_and_writer():
    app = cdk.App(context={"aws:cdk:bundling-stacks": []})
    settings = Settings("dev")
    env = cdk.Environment(region="ap-south-1")
    data = DataStack(app, "Data", settings=settings, env=env)
    domain_events = EventsStack(app, "Events", settings=settings, env=env)
    stack = cdk.Stack(app, "Handlers", env=env)

    def fn(cid):
        return lambda_.Function(
            stack,
            cid,
            runtime=lambda_.Runtime.PYTHON_3_12,
            handler="x.handler",
            code=lambda_.Code.from_inline("def handler(e, c): pass"),
        )

    writer, consumer = fn("Writer"), fn("Consumer")
    grant_state_changes(writer, data, domain_events)
    grant_event_consumer(consumer, data)
    domain_events.subscribe("ConsumerRule", consumer, ["ShareAccepted"])
    return app, Template.from_stack(stack)


def test_writer_gets_put_only_on_audit_and_publish_rights():
    _, t = _build_consumer_and_writer()
    audit_statements = [s for s in _statements(t) if "Audit" in json.dumps(s["Resource"])]
    assert audit_statements, "writer must be able to append to the audit table"
    for s in audit_statements:
        assert _actions(s) == {"dynamodb:PutItem"}
    all_actions = set().union(*(_actions(s) for s in _statements(t)))
    assert "events:PutEvents" in all_actions
    assert "sqs:SendMessage" in all_actions


def test_writer_env_names_match_backend_wiring():
    _, t = _build_consumer_and_writer()
    fns = t.find_resources("AWS::Lambda::Function")
    writer = next(f for k, f in fns.items() if k.startswith("Writer"))
    names = set(writer["Properties"]["Environment"]["Variables"])
    assert names == {"CORE_TABLE", "AUDIT_TABLE", "EVENT_BUS_NAME", "EVENT_DLQ_URL"}


def test_consumer_rule_routes_types_with_dead_letter_queue():
    _, t = _build_consumer_and_writer()
    (rule,) = t.find_resources("AWS::Events::Rule").values()
    props = rule["Properties"]
    assert props["EventPattern"] == {"source": ["annasetu"], "detail-type": ["ShareAccepted"]}
    (target,) = props["Targets"]
    assert "DeadLetterConfig" in target
    assert target["RetryPolicy"]["MaximumRetryAttempts"] == 8


def test_cross_stack_wiring_synthesizes_without_cycles():
    app, _ = _build_consumer_and_writer()
    app.synth()


def test_no_handler_in_any_stack_may_change_audit_entries(templates):
    for t in templates.values():
        for s in _statements(t):
            if "Audit" in json.dumps(s["Resource"]):
                assert not _actions(s) & set(AUDIT_FORBIDDEN_ACTIONS)
                assert "dynamodb:*" not in _actions(s)
