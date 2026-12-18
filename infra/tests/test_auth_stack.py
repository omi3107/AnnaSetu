from aws_cdk.assertions import Match


def test_user_pool_is_passwordless_email_code(templates):
    templates["auth"].has_resource_properties(
        "AWS::Cognito::UserPool",
        {
            "UserPoolTier": "ESSENTIALS",
            "UsernameAttributes": ["email"],
            "AutoVerifiedAttributes": ["email"],
            "Policies": Match.object_like(
                {"SignInPolicy": {"AllowedFirstAuthFactors": Match.array_with(["EMAIL_OTP"])}}
            ),
        },
    )


def test_pwa_client_user_auth_30_day_session(templates):
    templates["auth"].has_resource_properties(
        "AWS::Cognito::UserPoolClient",
        {
            "GenerateSecret": False,
            "ExplicitAuthFlows": Match.array_with(["ALLOW_USER_AUTH"]),
            "RefreshTokenValidity": 43200,  # minutes = 30 days
            "PreventUserExistenceErrors": "ENABLED",
        },
    )


def test_one_group_per_role(templates):
    groups = templates["auth"].find_resources("AWS::Cognito::UserPoolGroup")
    assert sorted(g["Properties"]["GroupName"] for g in groups.values()) == sorted(
        ["DONOR", "SITE_INCHARGE", "VOLUNTEER", "ORG_ADMIN", "PLATFORM_ADMIN"]
    )


def test_me_routes_use_cognito_authorizer(templates):
    t = templates["api"]
    t.has_resource_properties("AWS::ApiGateway::Resource", {"PathPart": "me"})
    for method in ("GET", "PATCH"):
        t.has_resource_properties(
            "AWS::ApiGateway::Method",
            {"HttpMethod": method, "AuthorizationType": "COGNITO_USER_POOLS"},
        )
    t.resource_count_is("AWS::ApiGateway::Authorizer", 1)


def test_ws_authorizer_gets_pool_from_auth_stack(templates):
    fns = templates["api"].find_resources("AWS::Lambda::Function")
    ws = next(f for f in fns.values() if "authorizer" in f["Properties"]["Handler"])
    env = ws["Properties"]["Environment"]["Variables"]
    assert env["USER_POOL_ID"] != "" and env["USER_POOL_CLIENT_ID"] != ""
