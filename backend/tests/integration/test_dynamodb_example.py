"""Example integration test: real boto3 calls against moto-mocked DynamoDB.

Pattern for adapter tests: create the AWS resource inside the test, call the
code under test, assert on what AWS now holds.
"""

import boto3


def test_put_and_get_item_round_trip(aws):
    dynamodb = boto3.resource("dynamodb", region_name=aws)
    table = dynamodb.create_table(
        TableName="annasetu-test",
        KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )

    table.put_item(Item={"pk": "LISTING#1", "meals": 120})

    item = table.get_item(Key={"pk": "LISTING#1"})["Item"]
    assert item == {"pk": "LISTING#1", "meals": 120}
