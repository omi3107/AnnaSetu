"""Email and Web Push channels for action-needed notifications (D90, D105).

Each renders the user's language from versioned templates and hands the result
to its adapter. Payloads hold only the text and the deep link (D27).
"""

import json
import logging
from collections.abc import Mapping
from typing import Any, Protocol

from annasetu.domain.notification_templates import Message, Templates

log = logging.getLogger(__name__)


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


class PushSender(Protocol):
    def send(self, subscription: Mapping[str, Any], payload: str) -> int: ...


class PushStore(Protocol):
    def push_subscriptions(self, user_id: str) -> list[dict[str, Any]]: ...
    def delete_push(self, user_id: str, subscription_id: str) -> bool: ...


GONE = (404, 410)


class PushChannel:
    """Sends to every device of the user; 404/410 deletes that device (criterion 8)."""

    def __init__(self, sender: PushSender, store: PushStore, templates: Templates) -> None:
        self._sender, self._store, self._templates = sender, store, templates

    def deliver(self, user: Mapping[str, Any], notification: Mapping[str, Any]) -> bool:
        user_id = str(notification["userId"])
        m = self._templates.render(
            notification["type"],
            user.get("preferredLanguage"),
            notification.get("params") or {},
            notification["deepLink"],
        )
        # Only type, short text and the deep link: no address or personal data (D27).
        payload = json.dumps(
            {
                "type": notification["type"],
                "title": m.title,
                "body": m.body.split("\n\n")[0],
                "link": notification["deepLink"],
                "notificationId": notification["notificationId"],
            },
            ensure_ascii=False,
        )
        sent = False
        for sub in self._store.push_subscriptions(user_id):
            try:
                status = self._sender.send(sub, payload)
            except Exception:
                log.exception("Push failed", extra={"subscriptionId": sub.get("subscriptionId")})
                continue
            if status in GONE:
                self._store.delete_push(user_id, str(sub["subscriptionId"]))
            elif 200 <= status < 300:
                sent = True
        return sent
