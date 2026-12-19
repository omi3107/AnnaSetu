from tests.test_api_stack import _fn_env


def test_site_routes_exist(templates):
    t = templates["api"]
    for part in ("headcount", "{date}", "{mealServiceId}", "pause"):
        t.has_resource_properties("AWS::ApiGateway::Resource", {"PathPart": part})


def test_sites_lambda_writes_state(templates):
    env = _fn_env(templates["api"], "annasetu.handlers.rest.sites.handler")
    for name in ("CORE_TABLE", "AUDIT_TABLE", "EVENT_BUS_NAME"):
        assert name in env, name


def test_job_delivered_feeds_the_delivery_counter(templates):
    from aws_cdk.assertions import Match

    templates["api"].has_resource_properties(
        "AWS::Events::Rule",
        {"EventPattern": Match.object_like({"detail-type": ["JobDelivered"]})},
    )
    env = _fn_env(templates["api"], "annasetu.handlers.events.delivery_counter.handler")
    assert "CORE_TABLE" in env
