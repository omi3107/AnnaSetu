"""D110 credit guard: budget alerts + spend-counter grants on every paid Lambda."""

import aws_cdk as cdk
from aws_cdk.assertions import Match, Template

from app import build


def _cost(**ctx):
    app = cdk.App(context={"stage": "dev", "aws:cdk:bundling-stacks": [], **ctx})
    return Template.from_stack(build(app)["cost"])


def test_budget_alerts_email_at_50_80_100_and_forecast():
    t = _cost(budgetEmail="ops@example.com", budgetUsd="40")
    budget = next(iter(t.find_resources("AWS::Budgets::Budget").values()))["Properties"]
    assert budget["Budget"]["BudgetLimit"] == {"Amount": 40, "Unit": "USD"}
    alerts = budget["NotificationsWithSubscribers"]
    got = {(a["Notification"]["Threshold"], a["Notification"]["NotificationType"]) for a in alerts}
    assert got == {(50, "ACTUAL"), (80, "ACTUAL"), (100, "ACTUAL"), (100, "FORECASTED")}
    assert alerts[0]["Subscribers"] == [{"SubscriptionType": "EMAIL", "Address": "ops@example.com"}]


def test_budget_without_email_still_synthesizes():
    _cost().resource_count_is("AWS::Budgets::Budget", 1)


def _env(fn):
    return fn["Properties"].get("Environment", {}).get("Variables", {})


def test_every_paid_lambda_can_count_spend(templates):
    api = templates["api"]
    paid = {
        lid
        for lid, fn in api.find_resources("AWS::Lambda::Function").items()
        if {"INTAKE_AI", "PLACE_INDEX", "ROUTES_ENABLED"} & set(_env(fn))
    }
    assert paid
    for lid in paid:
        assert "CORE_TABLE" in _env(api.find_resources("AWS::Lambda::Function")[lid])
    spend_stmt = Match.object_like(
        {
            "Action": "dynamodb:UpdateItem",
            "Condition": {"ForAllValues:StringLike": {"dynamodb:LeadingKeys": ["SPEND#*"]}},
        }
    )
    policies = api.find_resources(
        "AWS::IAM::Policy",
        {"Properties": {"PolicyDocument": {"Statement": Match.array_with([spend_stmt])}}},
    )
    assert len(policies) >= len(paid)
