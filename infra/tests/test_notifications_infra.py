from aws_cdk.assertions import Match

from annasetu_infra.stacks.api_stack import NOTIFIER_EVENTS
from tests.test_api_stack import _fn_env


def test_notifier_listens_to_every_notified_event(templates):
    templates["api"].has_resource_properties(
        "AWS::Events::Rule",
        {"EventPattern": Match.object_like({"detail-type": NOTIFIER_EVENTS})},
    )
    assert {"ShareOffered", "ShareAccepted", "ClockAlert", "DecisionMade"} <= set(NOTIFIER_EVENTS)


def test_notifier_can_store_and_push(templates):
    env = _fn_env(templates["api"], "annasetu.handlers.events.notifier.handler")
    for name in ("CORE_TABLE", "CONNECTIONS_TABLE", "WS_ENDPOINT"):
        assert name in env, name


def test_inbox_routes_exist(templates):
    t = templates["api"]
    for part in ("notifications", "read", "read-all"):
        t.has_resource_properties("AWS::ApiGateway::Resource", {"PathPart": part})
    assert "CORE_TABLE" in _fn_env(t, "annasetu.handlers.rest.notifications.handler")
