from tests.test_api_stack import _fn_env


def test_job_routes_exist(templates):
    t = templates["api"]
    for part in ("orgs", "{orgId}", "open-shares", "claim", "jobs", "release"):
        t.has_resource_properties("AWS::ApiGateway::Resource", {"PathPart": part})


def test_jobs_lambda_reads_and_writes_state(templates):
    env = _fn_env(templates["api"], "annasetu.handlers.rest.jobs.handler")
    for name in ("CORE_TABLE", "AUDIT_TABLE", "EVENT_BUS_NAME"):
        assert name in env, name
