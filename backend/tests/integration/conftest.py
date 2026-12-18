import pytest
from moto import mock_aws

REGION = "ap-south-1"  # all data stays in India


@pytest.fixture(autouse=True)
def aws(monkeypatch):
    """Mock every AWS call with moto; fake credentials so nothing reaches real AWS."""
    for key in ("AWS_PROFILE", "AWS_SESSION_TOKEN", "AWS_SECURITY_TOKEN"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.setenv("AWS_DEFAULT_REGION", REGION)
    with mock_aws():
        yield REGION


def pytest_collection_modifyitems(items):
    for item in items:
        if "integration" in item.path.parts:
            item.add_marker(pytest.mark.integration)


def _create_table(client, name, gsis=()):
    attrs = {"pk", "sk"}
    indexes = []
    for index, hash_key, range_key in gsis:
        attrs |= {hash_key, range_key}
        indexes.append(
            {
                "IndexName": index,
                "KeySchema": [
                    {"AttributeName": hash_key, "KeyType": "HASH"},
                    {"AttributeName": range_key, "KeyType": "RANGE"},
                ],
                "Projection": {"ProjectionType": "ALL"},
            }
        )
    params = dict(
        TableName=name,
        KeySchema=[
            {"AttributeName": "pk", "KeyType": "HASH"},
            {"AttributeName": "sk", "KeyType": "RANGE"},
        ],
        AttributeDefinitions=[{"AttributeName": a, "AttributeType": "S"} for a in sorted(attrs)],
        BillingMode="PAY_PER_REQUEST",
    )
    if indexes:
        params["GlobalSecondaryIndexes"] = indexes
    client.create_table(**params)
    return name


@pytest.fixture
def ddb(aws):
    import boto3

    return boto3.client("dynamodb", region_name=aws)


@pytest.fixture
def core_table(ddb):
    """Same keys and GSIs as infra DataStack."""
    gsis = [(f"GSI{n}", f"gsi{n}pk", f"gsi{n}sk") for n in range(1, 8)]
    return _create_table(ddb, "core", gsis)


@pytest.fixture
def audit_table(ddb):
    return _create_table(ddb, "audit", [("byActor", "byActorPk", "byActorSk")])


@pytest.fixture
def connections_table(ddb):
    return _create_table(
        ddb,
        "connections",
        [("byConnection", "connectionId", "pk"), ("byUser", "userId", "connectionId")],
    )


@pytest.fixture
def events_client(aws):
    import boto3

    return boto3.client("events", region_name=aws)


@pytest.fixture
def sqs_client(aws):
    import boto3

    return boto3.client("sqs", region_name=aws)


@pytest.fixture
def domain_bus(events_client, sqs_client):
    """Bus plus a rule that copies every event to a capture queue we can read."""
    bus = "annasetu-domain-test"
    events_client.create_event_bus(Name=bus)
    url = sqs_client.create_queue(QueueName="capture")["QueueUrl"]
    arn = sqs_client.get_queue_attributes(QueueUrl=url, AttributeNames=["QueueArn"])["Attributes"][
        "QueueArn"
    ]
    events_client.put_rule(
        Name="capture-all", EventBusName=bus, EventPattern='{"source": ["annasetu"]}'
    )
    events_client.put_targets(
        Rule="capture-all", EventBusName=bus, Targets=[{"Id": "q", "Arn": arn}]
    )
    return {"name": bus, "capture_url": url}


@pytest.fixture
def dead_letter_url(sqs_client):
    return sqs_client.create_queue(QueueName="domain-dlq")["QueueUrl"]


@pytest.fixture
def drain(sqs_client):
    """drain(url) -> all message bodies currently in that queue (and removes them)."""
    import json

    def _drain(url):
        bodies = []
        while True:
            msgs = sqs_client.receive_message(QueueUrl=url, MaxNumberOfMessages=10)
            if not msgs.get("Messages"):
                return bodies
            for m in msgs["Messages"]:
                bodies.append(json.loads(m["Body"]))
                sqs_client.delete_message(QueueUrl=url, ReceiptHandle=m["ReceiptHandle"])

    return _drain


@pytest.fixture
def rest_env(monkeypatch, core_table, audit_table, domain_bus, dead_letter_url):
    """Env vars `wiring` reads, pointing at the moto tables, bus and DLQ."""
    from annasetu.adapters import wiring

    wiring.client.cache_clear()
    for name, value in {
        "CORE_TABLE": core_table,
        "AUDIT_TABLE": audit_table,
        "EVENT_BUS_NAME": domain_bus["name"],
        "EVENT_DLQ_URL": dead_letter_url,
    }.items():
        monkeypatch.setenv(name, value)
    yield
    wiring.client.cache_clear()


@pytest.fixture
def media_bucket(aws, monkeypatch):
    """A moto S3 bucket, set as MEDIA_BUCKET for `wiring`."""
    import boto3

    boto3.client("s3", region_name=aws).create_bucket(
        Bucket="media-test", CreateBucketConfiguration={"LocationConstraint": aws}
    )
    monkeypatch.setenv("MEDIA_BUCKET", "media-test")
    return "media-test"


@pytest.fixture
def put_membership(ddb, core_table):
    """put_membership(user, role, scope, status='ACTIVE') writes a RoleMembership."""

    def _put(user_id, role, scope_id=None, status="ACTIVE"):
        sk = f"ROLE#{role}#{scope_id}" if scope_id else f"ROLE#{role}"
        ddb.put_item(
            TableName=core_table,
            Item={
                "pk": {"S": f"USER#{user_id}"},
                "sk": {"S": sk},
                "status": {"S": status},
                "version": {"N": "1"},
            },
        )

    return _put


def _api_event(
    method,
    *,
    sub="u1",
    email="a@x.in",
    body=None,
    headers=None,
    path_params=None,
    resource=None,
):
    """An API Gateway REST proxy event as the Cognito authorizer passes it on."""
    import json

    return {
        "httpMethod": method,
        "resource": resource,
        "headers": headers or {},
        "pathParameters": path_params,
        "body": None if body is None else json.dumps(body),
        "requestContext": {"authorizer": {"claims": {"sub": sub, "email": email}} if sub else {}},
    }


@pytest.fixture
def uow(ddb, core_table, audit_table, events_client, sqs_client, domain_bus, dead_letter_url):
    from annasetu.adapters.event_publisher import EventBridgePublisher
    from annasetu.adapters.unit_of_work import UnitOfWork

    publisher = EventBridgePublisher(
        events_client,
        sqs_client,
        bus_name=domain_bus["name"],
        dead_letter_url=dead_letter_url,
        sleep=lambda _s: None,
    )
    return UnitOfWork(ddb, core_table=core_table, audit_table=audit_table, publisher=publisher)


@pytest.fixture
def api_event():
    """api_event(method, sub=, email=, body=, headers=, path_params=) -> REST proxy event."""
    return _api_event
