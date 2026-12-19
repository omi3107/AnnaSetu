from aws_cdk.assertions import Match

from tests.test_api_stack import _fn_env


def test_aggregator_counts_impact_events(templates):
    t = templates["api"]
    t.has_resource_properties(
        "AWS::Events::Rule",
        {"EventPattern": Match.object_like({"detail-type": Match.array_with(["JobDelivered"])})},
    )
    env = _fn_env(t, "annasetu.handlers.events.impact_aggregator.handler")
    assert {"CORE_TABLE", "STATS_TABLE"} <= set(env)
    assert "AUDIT_TABLE" not in env and "EVENT_BUS_NAME" not in env


def test_public_impact_routes_need_no_sign_in(templates):
    t = templates["api"]
    for part in ("public", "impact", "views", "{view}"):
        t.has_resource_properties("AWS::ApiGateway::Resource", {"PathPart": part})
    env = _fn_env(t, "annasetu.handlers.rest.public_impact.handler")
    assert {"CORE_TABLE", "STATS_TABLE"} <= set(env)
    assert "AUDIT_TABLE" not in env


def test_api_stack_keeps_headroom_under_the_500_resource_cap(templates):
    count = len(templates["api"].to_json()["Resources"])
    assert count <= 450, count


def test_signed_in_impact_routes(templates):
    t = templates["api"]
    for part in ("journeys", "{listingId}", "hide", "me", "safety-metrics"):
        t.has_resource_properties("AWS::ApiGateway::Resource", {"PathPart": part})
    env = _fn_env(t, "annasetu.handlers.rest.impact.handler")
    assert {"CORE_TABLE", "AUDIT_TABLE", "STATS_TABLE"} <= set(env)
    assert "MEDIA_BUCKET" in _fn_env(t, "annasetu.handlers.rest.public_impact.handler")
