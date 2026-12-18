import json

import boto3
import pytest
from botocore.stub import Stubber

from annasetu.adapters.ws_push import ApiGatewaySender


@pytest.fixture
def stubbed(aws):
    client = boto3.client(
        "apigatewaymanagementapi", region_name=aws, endpoint_url="https://ws.example/v1"
    )
    with Stubber(client) as stub:
        yield client, stub


def test_sends_json_and_reports_delivered(stubbed):
    client, stub = stubbed
    stub.add_response(
        "post_to_connection",
        {},
        {"ConnectionId": "c1", "Data": json.dumps({"type": "pong"}).encode()},
    )
    assert ApiGatewaySender(client).send("c1", {"type": "pong"}) is True


def test_gone_connection_reports_not_delivered(stubbed):
    client, stub = stubbed
    stub.add_client_error(
        "post_to_connection", service_error_code="GoneException", http_status_code=410
    )
    assert ApiGatewaySender(client).send("c1", {"type": "x"}) is False


def test_other_errors_raise(stubbed):
    client, stub = stubbed
    stub.add_client_error("post_to_connection", service_error_code="LimitExceededException")
    with pytest.raises(Exception, match="LimitExceeded"):
        ApiGatewaySender(client).send("c1", {"type": "x"})
