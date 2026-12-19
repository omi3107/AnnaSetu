from tests.test_api_stack import _fn_env


def test_site_routes_exist(templates):
    t = templates["api"]
    for part in ("headcount", "{date}", "{mealServiceId}", "pause", "overview"):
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


def test_daily_headcount_reminder_plan(templates):
    from aws_cdk.assertions import Match

    t = templates["api"]
    t.has_resource_properties("AWS::Scheduler::ScheduleGroup", {"Name": "annasetu-sites-dev"})
    t.has_resource_properties(
        "AWS::Scheduler::Schedule",
        {
            "ScheduleExpression": "cron(5 0 * * ? *)",
            "ScheduleExpressionTimezone": "Asia/Kolkata",
            "Target": Match.object_like({"Input": '{"kind": "PLAN_HEADCOUNT_REMINDERS"}'}),
        },
    )
    env = _fn_env(t, "annasetu.handlers.scheduler.site_timer.handler")
    for name in ("SITE_SCHEDULE_GROUP", "SITE_SCHEDULER_ROLE_ARN", "CORE_TABLE"):
        assert name in env, name


def test_notifier_hears_headcount_missing(templates):
    from aws_cdk.assertions import Match

    templates["api"].has_resource_properties(
        "AWS::Events::Rule",
        {
            "EventPattern": Match.object_like(
                {"detail-type": Match.array_with(["HeadcountMissing"])}
            )
        },
    )
