from aws_cdk.assertions import Match


def test_clock_schedule_group(templates):
    templates["api"].has_resource_properties(
        "AWS::Scheduler::ScheduleGroup", {"Name": "annasetu-clock-dev"}
    )


def test_clock_alert_lambda_has_state_change_env(templates):
    templates["api"].has_resource_properties(
        "AWS::Lambda::Function",
        {
            "Handler": "annasetu.handlers.scheduler.clock_alert.handler",
            "Environment": {
                "Variables": Match.object_like(
                    {
                        "CORE_TABLE": Match.any_value(),
                        "AUDIT_TABLE": Match.any_value(),
                        "EVENT_BUS_NAME": Match.any_value(),
                    }
                )
            },
        },
    )


def test_scheduler_role_is_assumed_by_scheduler_only(templates):
    templates["api"].has_resource_properties(
        "AWS::IAM::Role",
        {
            "AssumeRolePolicyDocument": {
                "Statement": [
                    Match.object_like({"Principal": {"Service": "scheduler.amazonaws.com"}})
                ]
            }
        },
    )


def test_grant_clock_scheduling_scopes_to_clock_schedules():
    import aws_cdk as cdk
    from aws_cdk.assertions import Template

    from app import build

    app = cdk.App(context={"stage": "dev", "aws:cdk:bundling-stacks": []})
    api = build(app)["api"]
    fn = api.handler("ConfirmProbe", "annasetu.handlers.rest.health.handler")
    api.grant_clock_scheduling(fn)
    Template.from_stack(api).has_resource_properties(
        "AWS::IAM::Policy",
        {
            "PolicyDocument": {
                "Statement": Match.array_with(
                    [
                        Match.object_like(
                            {
                                "Action": ["scheduler:CreateSchedule", "scheduler:DeleteSchedule"],
                                "Resource": {
                                    "Fn::Join": Match.array_with(
                                        [Match.array_with([":schedule/annasetu-clock-dev/clock-*"])]
                                    )
                                },
                            }
                        )
                    ]
                )
            }
        },
    )
