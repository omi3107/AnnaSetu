"""WebSocket API: routes, $connect authorizer, per-handler least privilege (ticket 05)."""

import json

import aws_cdk as cdk
from aws_cdk import aws_lambda as lambda_
from aws_cdk.assertions import Template

from app import build


def _fn_actions(template, handler):
    fns = template.find_resources("AWS::Lambda::Function")
    (fn,) = [f for f in fns.values() if f["Properties"]["Handler"] == handler]
    role = fn["Properties"]["Role"]["Fn::GetAtt"][0]
    out = {}
    for policy in template.find_resources("AWS::IAM::Policy").values():
        if {"Ref": role} not in policy["Properties"]["Roles"]:
            continue
        for st in policy["Properties"]["PolicyDocument"]["Statement"]:
            actions = st["Action"] if isinstance(st["Action"], list) else [st["Action"]]
            if actions[0].startswith("xray:"):
                continue
            table = (
                "Core"
                if "Core" in json.dumps(st["Resource"])
                else ("Connections" if "Connections" in json.dumps(st["Resource"]) else "other")
            )
            out.setdefault(table, set()).update(actions)
    return out, fn["Properties"]["Environment"]["Variables"]


def test_routes_and_stage(templates):
    t = templates["api"]
    t.has_resource_properties(
        "AWS::ApiGatewayV2::Api",
        {"ProtocolType": "WEBSOCKET", "RouteSelectionExpression": "$request.body.action"},
    )
    keys = {
        r["Properties"]["RouteKey"] for r in t.find_resources("AWS::ApiGatewayV2::Route").values()
    }
    assert keys == {"$connect", "$disconnect", "subscribe", "unsubscribe", "ping"}
    t.has_resource_properties(
        "AWS::ApiGatewayV2::Stage",
        {
            "StageName": "v1",
            "AutoDeploy": True,
            "DefaultRouteSettings": {"ThrottlingRateLimit": 50, "ThrottlingBurstLimit": 100},
        },
    )


def test_only_connect_is_authorized_with_token_and_role(templates):
    t = templates["api"]
    t.has_resource_properties(
        "AWS::ApiGatewayV2::Authorizer",
        {
            "AuthorizerType": "REQUEST",
            "IdentitySource": ["route.request.querystring.token", "route.request.querystring.role"],
        },
    )
    routes = t.find_resources("AWS::ApiGatewayV2::Route").values()
    custom = [
        r["Properties"]["RouteKey"]
        for r in routes
        if r["Properties"]["AuthorizationType"] == "CUSTOM"
    ]
    assert custom == ["$connect"]


def test_subscribe_routes_reply_to_the_client(templates):
    routes = templates["api"].find_resources("AWS::ApiGatewayV2::RouteResponse")
    assert len(routes) == 3


def test_each_ws_handler_gets_only_what_it_needs(templates):
    t = templates["api"]
    base = "annasetu.handlers.websocket"
    assert _fn_actions(t, f"{base}.authorizer.handler")[0] == {"Core": {"dynamodb:GetItem"}}
    assert _fn_actions(t, f"{base}.connect.handler")[0] == {"Connections": {"dynamodb:PutItem"}}
    assert _fn_actions(t, f"{base}.disconnect.handler")[0] == {
        "Connections": {"dynamodb:Query", "dynamodb:BatchWriteItem"}
    }
    assert _fn_actions(t, f"{base}.messages.handler")[0] == {
        "Core": {"dynamodb:Query"},
        "Connections": {"dynamodb:PutItem", "dynamodb:DeleteItem"},
    }


def test_authorizer_denies_all_without_user_pool_context(templates):
    _, env = _fn_actions(templates["api"], "annasetu.handlers.websocket.authorizer.handler")
    assert env["USER_POOL_ID"] == "" and env["USER_POOL_CLIENT_ID"] == ""


def test_user_pool_from_context():
    app = cdk.App(
        context={
            "aws:cdk:bundling-stacks": [],
            "userPoolId": "ap-south-1_X",
            "userPoolClientId": "c",
        }
    )
    t = Template.from_stack(build(app)["api"])
    _, env = _fn_actions(t, "annasetu.handlers.websocket.authorizer.handler")
    assert env["USER_POOL_ID"] == "ap-south-1_X" and env["USER_POOL_CLIENT_ID"] == "c"


def test_grant_push_allows_manage_connections_and_sets_endpoint():
    app = cdk.App(context={"aws:cdk:bundling-stacks": []})
    api = build(app)["api"]
    fn = lambda_.Function(
        api,
        "Pusher",
        runtime=lambda_.Runtime.PYTHON_3_12,
        handler="pusher.handler",
        code=lambda_.Code.from_inline("def handler(e, c): pass"),
    )
    api.grant_push(fn)
    t = Template.from_stack(api)
    actions, env = _fn_actions(t, "pusher.handler")
    assert actions["Connections"] == {"dynamodb:Query", "dynamodb:BatchWriteItem"}
    assert "execute-api:ManageConnections" in actions["other"]
    assert {"CONNECTIONS_TABLE", "WS_ENDPOINT"} <= set(env)
