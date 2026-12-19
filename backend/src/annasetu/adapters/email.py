"""Email for action-needed alerts (D81): SNS for the demo, SES later behind the same port.

- `SqsEmailOutbox`: the Notifier queues `{userId, subject, body}`; the queue retries
  3 times, then dead-letters (alarmed), so email never blocks in-app delivery.
- `SnsEmailSender`: one topic; each user's email subscription has the filter policy
  `{"userId": [<id>]}`, so a publish with that attribute reaches only them. The
  queue holds no email address.
"""

import json
from collections.abc import Mapping
from typing import Any, Protocol


class EmailSender(Protocol):
    def send(self, user_id: str, subject: str, body: str) -> None: ...


class SnsEmailSender:
    def __init__(self, sns_client: Any, *, topic_arn: str) -> None:
        self._sns = sns_client
        self._topic = topic_arn

    def send(self, user_id: str, subject: str, body: str) -> None:
        self._sns.publish(
            TopicArn=self._topic,
            Subject=subject,
            Message=body,
            MessageAttributes={"userId": {"DataType": "String", "StringValue": user_id}},
        )

    def subscribe(self, user_id: str, email: str) -> str:
        """Demo set-up per seeded user; SNS mails a confirmation link first (D81)."""
        out = self._sns.subscribe(
            TopicArn=self._topic,
            Protocol="email",
            Endpoint=email,
            Attributes={"FilterPolicy": json.dumps({"userId": [user_id]})},
            ReturnSubscriptionArn=True,
        )
        return str(out["SubscriptionArn"])


class SqsEmailOutbox:
    def __init__(self, sqs_client: Any, *, queue_url: str) -> None:
        self._sqs = sqs_client
        self._url = queue_url

    def send(self, message: Mapping[str, str]) -> None:
        self._sqs.send_message(QueueUrl=self._url, MessageBody=json.dumps(dict(message)))
