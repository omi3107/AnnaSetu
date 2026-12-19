"""Email and Web Push channels for action-needed notifications (D90, D105).

Each renders the user's language from versioned templates and hands the result
to its adapter. Payloads hold only the text and the deep link (D27).
"""

from collections.abc import Mapping
from typing import Any, Protocol

from annasetu.domain.notification_templates import Message, Templates


class Outbox(Protocol):
    def send(self, message: Mapping[str, str]) -> None: ...


def _message(
    templates: Templates, app_url: str, user: Mapping[str, Any], n: Mapping[str, Any]
) -> Message:
    link = f"{app_url.rstrip('/')}{n['deepLink']}"
    return templates.render(n["type"], user.get("preferredLanguage"), n.get("params") or {}, link)


class EmailChannel:
    """Queues one email; the sender Lambda publishes it (retries, DLQ)."""

    def __init__(self, outbox: Outbox, templates: Templates, *, app_url: str) -> None:
        self._outbox, self._templates, self._app_url = outbox, templates, app_url

    def deliver(self, user: Mapping[str, Any], notification: Mapping[str, Any]) -> bool:
        m = _message(self._templates, self._app_url, user, notification)
        self._outbox.send(
            {
                "userId": str(notification["userId"]),
                "notificationId": str(notification["notificationId"]),
                "subject": m.email_subject,
                "body": m.email_body,
            }
        )
        return True
