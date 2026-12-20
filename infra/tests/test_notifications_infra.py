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


def test_email_outbox_dead_letters_after_three_failures_with_alarm(templates):
    t = templates["api"]
    t.has_resource_properties(
        "AWS::SQS::Queue",
        {"RedrivePolicy": Match.object_like({"maxReceiveCount": 3})},
    )
    t.has_resource_properties(
        "AWS::CloudWatch::Alarm",
        {"AlarmDescription": Match.string_like_regexp("criterion 13")},
    )
    t.has_resource_properties(
        "AWS::Lambda::EventSourceMapping", {"FunctionResponseTypes": ["ReportBatchItemFailures"]}
    )
    t.resource_count_is("AWS::SNS::Topic", 1)


def test_email_wiring(templates):
    t = templates["api"]
    notifier = _fn_env(t, "annasetu.handlers.events.notifier.handler")
    assert "EMAIL_OUTBOX_URL" in notifier and "APP_URL" in notifier
    assert "EMAIL_TOPIC_ARN" in _fn_env(t, "annasetu.handlers.queue.email_sender.handler")


def test_push_subscription_routes_and_vapid_secret(templates):
    t = templates["api"]
    t.has_resource_properties("AWS::ApiGateway::Resource", {"PathPart": "push-subscriptions"})
    t.resource_count_is("AWS::SecretsManager::Secret", 2)  # VAPID + Gemini (D111)
    assert "VAPID_SECRET_ARN" in _fn_env(t, "annasetu.handlers.events.notifier.handler")


def test_notification_prefs_route(templates):
    templates["api"].has_resource_properties(
        "AWS::ApiGateway::Resource", {"PathPart": "notification-prefs"}
    )


def test_live_updates_consumer_and_position_push(templates):
    t = templates["api"]
    assert "WS_ENDPOINT" in _fn_env(t, "annasetu.handlers.events.live_updates.handler")
    assert "WS_ENDPOINT" in _fn_env(t, "annasetu.handlers.rest.jobs.handler")
