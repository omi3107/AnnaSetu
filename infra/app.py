#!/usr/bin/env python3
"""CDK entry point. Stage from context: `cdk synth -c stage=dev` (default dev)."""

import os

import aws_cdk as cdk

from annasetu_infra.settings import REGION, Settings
from annasetu_infra.stacks.api_stack import ApiStack
from annasetu_infra.stacks.auth_stack import AuthStack
from annasetu_infra.stacks.cost_stack import CostStack
from annasetu_infra.stacks.data_stack import DataStack
from annasetu_infra.stacks.events_stack import EventsStack


def build(app: cdk.App) -> dict[str, cdk.Stack]:
    settings = Settings(stage=app.node.try_get_context("stage") or "dev")
    env = cdk.Environment(account=os.environ.get("CDK_DEFAULT_ACCOUNT"), region=REGION)
    p = settings.prefix

    data = DataStack(app, f"{p}-Data", settings=settings, env=env)
    domain_events = EventsStack(app, f"{p}-Events", settings=settings, env=env)
    auth = AuthStack(app, f"{p}-Auth", settings=settings, env=env)
    api = ApiStack(
        app,
        f"{p}-Api",
        settings=settings,
        data=data,
        domain_events=domain_events,
        auth=auth,
        env=env,
    )

    # Budget alerts (D110): `-c budgetEmail=you@example.com -c budgetUsd=50` at deploy time;
    # the email is never committed.
    cost = CostStack(
        app,
        f"{p}-Cost",
        settings=settings,
        limit_usd=float(app.node.try_get_context("budgetUsd") or 50),
        alert_email=app.node.try_get_context("budgetEmail"),
        env=env,
    )

    for stack in (data, domain_events, auth, api, cost):
        cdk.Tags.of(stack).add("project", "annasetu")
        cdk.Tags.of(stack).add("stage", settings.stage)
    return {"data": data, "events": domain_events, "auth": auth, "api": api, "cost": cost}


if __name__ == "__main__":
    app = cdk.App()
    build(app)
    app.synth()
