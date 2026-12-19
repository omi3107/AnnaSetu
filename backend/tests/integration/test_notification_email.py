"""Email for action-needed alerts (notifications 03: criteria 1, 11, 13; D81)."""

import json

import boto3
import pytest
from test_notifier import NOW, OFFER, SENSITIVE_ADDRESS, event
from test_notifier import w as w  # noqa: F401 - fixture

from annasetu.adapters.email import SnsEmailSender, SqsEmailOutbox
from annasetu.config.loader import load_config
from annasetu.domain.notification_templates import Templates
from annasetu.handlers.queue.email_sender import send_batch
from annasetu.services import notifications as svc
from annasetu.services.notification_channels import EmailChannel

TEMPLATES = Templates.from_config(load_config("notification_templates_v1"))


@pytest.fixture
def outbox(sqs_client):
    url = sqs_client.create_queue(QueueName="email-outbox")["QueueUrl"]
    return url, SqsEmailOutbox(sqs_client, queue_url=url)


def queued(sqs_client, url):
    out = sqs_client.receive_message(QueueUrl=url, MaxNumberOfMessages=10)
    return [json.loads(m["Body"]) for m in out.get("Messages", [])]


def email_ports(w, outbox):  # noqa: F811
    ports = w.ports(channels=False)
    ports.channels = {"email": EmailChannel(outbox, TEMPLATES, app_url="https://app.test/")}
    return ports


def test_criterion_1_action_needed_alert_queues_one_email_without_personal_data(
    w,  # noqa: F811
    outbox,
    sqs_client,
):
    url, box = outbox
    svc.notify(email_ports(w, box), event("ShareOffered", "SH1", OFFER), now=NOW)
    [msg] = queued(sqs_client, url)
    assert msg["userId"] == "si"
    assert msg["subject"] == "New Offer: 40 Plates"
    assert msg["body"].endswith("https://app.test/offers?role=SITE_INCHARGE:S1")
    assert SENSITIVE_ADDRESS not in json.dumps(msg) and "@" not in json.dumps(msg)


def test_info_rows_send_no_email(w, outbox, sqs_client):  # noqa: F811
    url, box = outbox
    svc.notify(email_ports(w, box), event("ShareRejected", "SH1", OFFER), now=NOW)
    assert queued(sqs_client, url) == []


def test_criterion_11_hindi_user_gets_hindi_email(w, outbox, sqs_client):  # noqa: F811
    url, box = outbox
    w.users["si"]["preferredLanguage"] = "hi"
    svc.notify(email_ports(w, box), event("ShareOffered", "SH1", OFFER), now=NOW)
    [msg] = queued(sqs_client, url)
    assert msg["subject"].isascii()  # SNS rule; Hindi title is in the body
    assert "नया ऑफ़र: 40 प्लेट" in msg["body"]


def test_email_off_sends_none(w, outbox, sqs_client):  # noqa: F811
    url, box = outbox
    w.users["si"]["notificationPrefs"] = {"email": False, "push": True}
    out = svc.notify(email_ports(w, box), event("ShareOffered", "SH1", OFFER), now=NOW)
    assert out.created == 1 and queued(sqs_client, url) == []


def test_sns_sender_reaches_only_that_user(aws, sqs_client):
    sns = boto3.client("sns", region_name=aws)
    topic = sns.create_topic(Name="notification-email")["TopicArn"]
    inboxes = {}
    for user in ("u1", "u2"):
        url = sqs_client.create_queue(QueueName=f"mail-{user}")["QueueUrl"]
        arn = sqs_client.get_queue_attributes(QueueUrl=url, AttributeNames=["QueueArn"])[
            "Attributes"
        ]["QueueArn"]
        sns.subscribe(
            TopicArn=topic,
            Protocol="sqs",
            Endpoint=arn,
            Attributes={
                "FilterPolicy": json.dumps({"userId": [user]}),
                "RawMessageDelivery": "true",
            },
        )
        inboxes[user] = url
    sender = SnsEmailSender(sns, topic_arn=topic)
    sender.send("u1", "New Offer: 40 Plates", "Open: https://app.test/offers")
    got = sqs_client.receive_message(QueueUrl=inboxes["u1"]).get("Messages", [])
    assert [m["Body"] for m in got] == ["Open: https://app.test/offers"]
    assert sqs_client.receive_message(QueueUrl=inboxes["u2"]).get("Messages", []) == []
    assert sender.subscribe("u3", "u3@example.in").startswith("arn:aws:sns")


def test_criterion_13_failures_are_reported_then_dead_lettered(sqs_client):
    dlq = sqs_client.create_queue(QueueName="email-dlq")["QueueUrl"]
    dlq_arn = sqs_client.get_queue_attributes(QueueUrl=dlq, AttributeNames=["QueueArn"])[
        "Attributes"
    ]["QueueArn"]
    url = sqs_client.create_queue(
        QueueName="email-outbox-redrive",
        Attributes={
            "RedrivePolicy": json.dumps({"deadLetterTargetArn": dlq_arn, "maxReceiveCount": "3"}),
            "VisibilityTimeout": "0",
        },
    )["QueueUrl"]
    SqsEmailOutbox(sqs_client, queue_url=url).send({"userId": "u1", "subject": "s", "body": "b"})

    class Down:
        def send(self, *_a):
            raise RuntimeError("SNS down")

    for _ in range(3):
        records = sqs_client.receive_message(QueueUrl=url).get("Messages", [])
        event = {"Records": [{"messageId": m["MessageId"], "body": m["Body"]} for m in records]}
        assert send_batch(Down(), event)["batchItemFailures"] == [
            {"itemIdentifier": m["MessageId"]} for m in records
        ]
    assert sqs_client.receive_message(QueueUrl=url).get("Messages", []) == []
    assert len(sqs_client.receive_message(QueueUrl=dlq).get("Messages", [])) == 1


def test_sender_sends_each_record():
    sent = []

    class Ok:
        def send(self, *a):
            sent.append(a)

    body = json.dumps({"userId": "u1", "subject": "s", "body": "b"})
    assert send_batch(Ok(), {"Records": [{"messageId": "m1", "body": body}]}) == {
        "batchItemFailures": []
    }
    assert sent == [("u1", "s", "b")]
