from tests.test_api_stack import _fn_env


def test_job_routes_exist(templates):
    t = templates["api"]
    for part in ("orgs", "{orgId}", "open-shares", "claim", "jobs", "release"):
        t.has_resource_properties("AWS::ApiGateway::Resource", {"PathPart": part})


def test_jobs_lambda_reads_and_writes_state(templates):
    env = _fn_env(templates["api"], "annasetu.handlers.rest.jobs.handler")
    for name in ("CORE_TABLE", "AUDIT_TABLE", "EVENT_BUS_NAME"):
        assert name in env, name


def test_job_timer_group_and_alert_rule(templates):
    from aws_cdk.assertions import Match

    t = templates["api"]
    t.has_resource_properties("AWS::Scheduler::ScheduleGroup", {"Name": "annasetu-jobs-dev"})
    t.has_resource_properties(
        "AWS::Events::Rule",
        {"EventPattern": Match.object_like({"detail-type": ["ShareAccepted", "JobReleased"]})},
    )


def test_job_lambdas_can_schedule_timers(templates):
    for handler in (
        "annasetu.handlers.rest.jobs.handler",
        "annasetu.handlers.events.jobs.handler",
        "annasetu.handlers.scheduler.job_timer.handler",
    ):
        env = _fn_env(templates["api"], handler)
        for name in ("JOB_SCHEDULE_GROUP", "JOB_SCHEDULER_ROLE_ARN", "CORE_TABLE"):
            assert name in env, (handler, name)
        assert ("JOB_TIMER_TARGET_ARN" in env) != ("job_timer" in handler)


def test_job_tracker_and_tracking_routes(templates):
    t = templates["api"]
    t.has_resource_properties("AWS::Location::Tracker", {"TrackerName": "annasetu-jobs-dev"})
    for part in ("start-trip", "positions", "position"):
        t.has_resource_properties("AWS::ApiGateway::Resource", {"PathPart": part})
    env = _fn_env(t, "annasetu.handlers.rest.jobs.handler")
    assert env["JOB_TRACKER_NAME"] == "annasetu-jobs-dev" and env["ROUTES_ENABLED"] == "1"


def test_jobs_lambda_can_reschedule_and_cancel_clock_alerts(templates):
    env = _fn_env(templates["api"], "annasetu.handlers.rest.jobs.handler")
    assert "CLOCK_SCHEDULE_GROUP" in env and "OFFER_SCHEDULE_GROUP" in env
    templates["api"].has_resource_properties("AWS::ApiGateway::Resource", {"PathPart": "pickup"})


def test_split_proof_route_and_media_read(templates):
    templates["api"].has_resource_properties("AWS::ApiGateway::Resource", {"PathPart": "split-proof"})
    assert "MEDIA_BUCKET" in _fn_env(templates["api"], "annasetu.handlers.rest.jobs.handler")


def test_delivery_routes(templates):
    for part in ("handover", "confirm-delivery", "discard", "site-outcome"):
        templates["api"].has_resource_properties("AWS::ApiGateway::Resource", {"PathPart": part})


def test_org_active_jobs_route(templates):
    templates["api"].has_resource_properties("AWS::ApiGateway::Resource", {"PathPart": "active-jobs"})
