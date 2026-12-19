from tests.test_api_stack import _fn_env


def test_site_routes_exist(templates):
    t = templates["api"]
    for part in ("headcount", "{date}", "{mealServiceId}", "pause"):
        t.has_resource_properties("AWS::ApiGateway::Resource", {"PathPart": part})


def test_sites_lambda_writes_state(templates):
    env = _fn_env(templates["api"], "annasetu.handlers.rest.sites.handler")
    for name in ("CORE_TABLE", "AUDIT_TABLE", "EVENT_BUS_NAME"):
        assert name in env, name
