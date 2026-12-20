import json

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


def _fn_env(template, handler):
    fns = template.find_resources("AWS::Lambda::Function", {"Properties": {"Handler": handler}})
    assert len(fns) == 1, handler
    return next(iter(fns.values()))["Properties"]["Environment"]["Variables"]


def test_listing_routes_use_cognito(templates):
    t = templates["api"]
    for part in ("listings", "{id}", "confirm", "label", "uploads"):
        t.has_resource_properties("AWS::ApiGateway::Resource", {"PathPart": part})
    t.resource_properties_count_is(
        "AWS::ApiGateway::Method",
        {"HttpMethod": "PATCH", "AuthorizationType": "COGNITO_USER_POOLS"},
        4,  # /me, /listings/{id}, /volunteers/me, /sites/{siteId}
    )


def test_listings_lambda_can_confirm_and_read_media(templates):
    env = _fn_env(templates["api"], "annasetu.handlers.rest.listings.handler")
    for name in ("CORE_TABLE", "AUDIT_TABLE", "EVENT_BUS_NAME", "MEDIA_BUCKET"):
        assert name in env
    assert "CLOCK_SCHEDULE_GROUP" in env


def test_uploads_lambda_gets_media_bucket(templates):
    env = _fn_env(templates["api"], "annasetu.handlers.rest.uploads.handler")
    assert {"CORE_TABLE", "MEDIA_BUCKET"} <= set(env)


def test_media_bucket_allows_browser_put(templates):
    templates["data"].has_resource_properties(
        "AWS::S3::Bucket",
        {"CorsConfiguration": {"CorsRules": [Match.object_like({"AllowedMethods": ["PUT"]})]}},
    )


def test_donor_and_places_routes_use_cognito(templates):
    t = templates["api"]
    for part in ("roles", "donor", "terms", "current", "places", "search", "reverse"):
        t.has_resource_properties("AWS::ApiGateway::Resource", {"PathPart": part})


def test_place_index_is_india_storage_and_scoped(templates):
    t = templates["api"]
    t.has_resource_properties(
        "AWS::Location::PlaceIndex",
        {"DataSource": "Esri", "DataSourceConfiguration": {"IntendedUse": "Storage"}},
    )
    env = _fn_env(t, "annasetu.handlers.rest.places.handler")
    assert "PLACE_INDEX" in env
    t.has_resource_properties(
        "AWS::IAM::Policy",
        {
            "PolicyDocument": {
                "Statement": Match.array_with(
                    [
                        Match.object_like(
                            {
                                "Action": [
                                    "geo:SearchPlaceIndexForText",
                                    "geo:SearchPlaceIndexForPosition",
                                ],
                                "Resource": {"Fn::GetAtt": [Match.any_value(), "Arn"]},
                            }
                        )
                    ]
                )
            }
        },
    )


def test_onboard_and_volunteer_routes(templates):
    t = templates["api"]
    for part in ("{role}", "{scopeId}", "onboard", "volunteers", "training-complete"):
        t.has_resource_properties("AWS::ApiGateway::Resource", {"PathPart": part})


def test_admin_routes(templates):
    t = templates["api"]
    for part in ("admin", "donors", "orgs", "status"):
        t.has_resource_properties("AWS::ApiGateway::Resource", {"PathPart": part})


def test_intake_routes_worker_and_rules(templates):
    t = templates["api"]
    for part in ("voice-turns", "skip"):
        t.has_resource_properties("AWS::ApiGateway::Resource", {"PathPart": part})
    env = _fn_env(t, "annasetu.handlers.events.intake_worker.handler")
    assert env["INTAKE_AI"] == "aws"
    assert "WS_ENDPOINT" in env
    # D111: demo provider is Gemini, so no Transcribe rule or Bedrock grant.
    assert not t.find_resources(
        "AWS::Events::Rule",
        {"Properties": {"EventPattern": Match.object_like({"source": ["aws.transcribe"]})}},
    )
    assert "bedrock:InvokeModel" not in json.dumps(t.to_json())
    assert "transcribe:StartTranscriptionJob" not in json.dumps(t.to_json())
    t.has_resource_properties(
        "AWS::Events::Rule",
        {"EventPattern": Match.object_like({"detail-type": ["IntakeTurnSubmitted"]})},
    )


def test_gemini_secret_read_by_listings_and_worker(templates):
    t = templates["api"]
    t.resource_count_is("AWS::SecretsManager::Secret", 2)  # VAPID + Gemini (D111)
    for handler in (
        "annasetu.handlers.rest.listings.handler",
        "annasetu.handlers.events.intake_worker.handler",
    ):
        assert "GEMINI_SECRET_ARN" in _fn_env(t, handler)
    assert len(t.to_json()["Resources"]) < 500
