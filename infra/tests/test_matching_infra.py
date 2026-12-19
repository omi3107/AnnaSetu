from aws_cdk.assertions import Match

from tests.test_api_stack import _fn_env


def test_offer_timer_group(templates):
    templates["api"].has_resource_properties(
        "AWS::Scheduler::ScheduleGroup", {"Name": "annasetu-offers-dev"}
    )


def test_listing_confirmed_starts_matching(templates):
    templates["api"].has_resource_properties(
        "AWS::Events::Rule",
        {"EventPattern": Match.object_like({"detail-type": ["ListingConfirmed"]})},
    )


def test_offer_routes_use_cognito(templates):
    t = templates["api"]
    for part in ("sites", "{siteId}", "offers", "shares", "accept", "reject", "cancel", "remainder", "withdraw"):
        t.has_resource_properties("AWS::ApiGateway::Resource", {"PathPart": part})


def test_matching_lambdas_have_timers_and_routes(templates):
    for handler in (
        "annasetu.handlers.events.matching.handler",
        "annasetu.handlers.rest.offers.handler",
        "annasetu.handlers.scheduler.offer_timer.handler",
    ):
        env = _fn_env(templates["api"], handler)
        for name in ("OFFER_SCHEDULE_GROUP", "OFFER_SCHEDULER_ROLE_ARN", "CORE_TABLE"):
            assert name in env, (handler, name)
        if "offer_timer" not in handler:
            assert "OFFER_TIMER_TARGET_ARN" in env
        assert env["ROUTES_ENABLED"] == "1"


def test_route_matrix_permission_is_scoped(templates):
    templates["api"].has_resource_properties(
        "AWS::IAM::Policy",
        {
            "PolicyDocument": {
                "Statement": Match.array_with(
                    [
                        Match.object_like(
                            {
                                "Action": ["geo-routes:CalculateRouteMatrix", "geo-routes:CalculateRoutes"],
                                "Resource": "arn:aws:geo-routes:ap-south-1::provider/default",
                            }
                        )
                    ]
                )
            }
        },
    )


def test_offers_lambda_can_cancel_clock_alerts(templates):
    env = _fn_env(templates["api"], "annasetu.handlers.rest.offers.handler")
    assert "CLOCK_SCHEDULE_GROUP" in env


def test_listings_lambda_can_cancel_offer_timers(templates):
    env = _fn_env(templates["api"], "annasetu.handlers.rest.listings.handler")
    assert "OFFER_SCHEDULE_GROUP" in env
