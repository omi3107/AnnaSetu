from aws_cdk.assertions import Match


def test_rest_api_stage_v1_with_throttling(templates):
    templates["api"].has_resource_properties(
        "AWS::ApiGateway::Stage",
        {
            "StageName": "v1",
            "TracingEnabled": True,
            "MethodSettings": Match.array_with(
                [Match.object_like({"ThrottlingRateLimit": 50, "ThrottlingBurstLimit": 100})]
            ),
        },
    )


def test_health_is_get_without_auth(templates):
    t = templates["api"]
    t.has_resource_properties("AWS::ApiGateway::Resource", {"PathPart": "health"})
    t.has_resource_properties(
        "AWS::ApiGateway::Method", {"HttpMethod": "GET", "AuthorizationType": "NONE"}
    )
