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
