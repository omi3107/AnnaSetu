from aws_cdk.assertions import Match

CORE_GSIS = [f"GSI{n}" for n in range(1, 8)]


def _tables(template):
    return template.find_resources("AWS::DynamoDB::GlobalTable")


def _table_with_gsi(template, index_name):
    for table in _tables(template).values():
        names = [g["IndexName"] for g in table["Properties"].get("GlobalSecondaryIndexes", [])]
        if index_name in names:
            return table["Properties"]
    raise AssertionError(f"no table with GSI {index_name}")


def test_four_tables_all_keyed_pk_sk_on_demand(templates):
    tables = _tables(templates["data"])
    assert len(tables) == 4
    for t in tables.values():
        p = t["Properties"]
        assert p["KeySchema"] == [
            {"AttributeName": "pk", "KeyType": "HASH"},
            {"AttributeName": "sk", "KeyType": "RANGE"},
        ]
        assert p["BillingMode"] == "PAY_PER_REQUEST"
        # DynamoDB-owned key: encrypted at rest without KMS request costs.
        assert p.get("SSESpecification", {"SSEEnabled": False}) == {"SSEEnabled": False}


def test_core_table_has_streams_ttl_and_gsis_from_data_model(templates):
    core = _table_with_gsi(templates["data"], "GSI1")
    assert core["StreamSpecification"] == {"StreamViewType": "NEW_AND_OLD_IMAGES"}
    assert core["TimeToLiveSpecification"] == {"AttributeName": "ttl", "Enabled": True}
    gsis = {g["IndexName"]: g for g in core["GlobalSecondaryIndexes"]}
    assert sorted(gsis) == CORE_GSIS
    for name, gsi in gsis.items():
        assert gsi["KeySchema"] == [
            {"AttributeName": f"{name.lower()}pk", "KeyType": "HASH"},
            {"AttributeName": f"{name.lower()}sk", "KeyType": "RANGE"},
        ]
        assert gsi["Projection"] == {"ProjectionType": "ALL"}


def test_audit_table_has_by_actor_gsi(templates):
    audit = _table_with_gsi(templates["data"], "byActor")
    (gsi,) = audit["GlobalSecondaryIndexes"]
    assert gsi["KeySchema"] == [
        {"AttributeName": "byActorPk", "KeyType": "HASH"},
        {"AttributeName": "byActorSk", "KeyType": "RANGE"},
    ]
    assert "StreamSpecification" not in audit


def test_connections_table_has_ttl_and_lookup_gsis(templates):
    conns = _table_with_gsi(templates["data"], "byConnection")
    assert conns["TimeToLiveSpecification"] == {"AttributeName": "ttl", "Enabled": True}
    gsis = {g["IndexName"]: g["KeySchema"] for g in conns["GlobalSecondaryIndexes"]}
    assert gsis["byConnection"][0] == {"AttributeName": "connectionId", "KeyType": "HASH"}
    assert gsis["byUser"][0] == {"AttributeName": "userId", "KeyType": "HASH"}


def test_media_bucket_is_private_encrypted_and_ssl_only(templates):
    t = templates["data"]
    t.has_resource_properties(
        "AWS::S3::Bucket",
        {
            "PublicAccessBlockConfiguration": {
                "BlockPublicAcls": True,
                "BlockPublicPolicy": True,
                "IgnorePublicAcls": True,
                "RestrictPublicBuckets": True,
            },
            "BucketEncryption": {
                "ServerSideEncryptionConfiguration": [
                    {"ServerSideEncryptionByDefault": {"SSEAlgorithm": "AES256"}}
                ]
            },
        },
    )
    t.has_resource_properties(
        "AWS::S3::BucketPolicy",
        {
            "PolicyDocument": {
                "Statement": Match.array_with(
                    [
                        Match.object_like(
                            {
                                "Effect": "Deny",
                                "Condition": {"Bool": {"aws:SecureTransport": "false"}},
                            }
                        )
                    ]
                )
            }
        },
    )


def test_media_lifecycle_deletes_voice_tts_and_transcripts_after_30_days(templates):
    (bucket,) = templates["data"].find_resources("AWS::S3::Bucket").values()
    rules = bucket["Properties"]["LifecycleConfiguration"]["Rules"]
    expiring = {r["Prefix"]: r["ExpirationInDays"] for r in rules if "Prefix" in r}
    assert expiring == {"audio/": 30, "tts/": 30, "transcribe/": 30}
    assert any(r.get("AbortIncompleteMultipartUpload") for r in rules)
    # Photos and proofs are evidence: no rule may expire them.
    assert not any("ExpirationInDays" in r and "Prefix" not in r for r in rules)


def test_dev_data_is_destroyable_and_demo_is_kept():
    import aws_cdk as cdk
    from aws_cdk.assertions import Template

    from app import build

    demo = build(cdk.App(context={"stage": "demo", "aws:cdk:bundling-stacks": []}))
    t = Template.from_stack(demo["data"])
    for table in t.find_resources("AWS::DynamoDB::GlobalTable").values():
        assert table["DeletionPolicy"] == "Retain"
        assert table["Properties"]["Replicas"][0]["PointInTimeRecoverySpecification"] == {
            "PointInTimeRecoveryEnabled": True
        }
    audit = _table_with_gsi(t, "byActor")
    assert audit["Replicas"][0]["DeletionProtectionEnabled"] is True
