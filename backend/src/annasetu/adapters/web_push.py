"""Web Push with VAPID (D90). `pywebpush` is imported only when a push is sent, so
the rest of the backend (and its tests) runs without it."""

import json
import logging
from collections.abc import Mapping
from typing import Any, Protocol

log = logging.getLogger(__name__)

GONE_STATUSES = (404, 410)  # expired or unsubscribed: delete the subscription


class PushSender(Protocol):
    def send(self, subscription: Mapping[str, Any], payload: str) -> int:
        """HTTP status from the push service (201 = accepted)."""
        ...


class VapidPushSender:
    def __init__(self, *, private_key: str, subject: str, ttl_s: int = 600) -> None:
        self._key, self._subject, self._ttl = private_key, subject, ttl_s

    def send(self, subscription: Mapping[str, Any], payload: str) -> int:
        from pywebpush import WebPushException, webpush  # needs `pywebpush` (D90)

        try:
            res = webpush(
                subscription_info={
                    "endpoint": subscription["endpoint"],
                    "keys": dict(subscription["keys"]),
                },
                data=payload,
                vapid_private_key=self._key,
                vapid_claims={"sub": self._subject},
                ttl=self._ttl,
            )
        except WebPushException as e:
            if e.response is not None:
                return int(e.response.status_code)
            raise
        return int(getattr(res, "status_code", 201))


def vapid_from_secret(secrets_client: Any, secret_id: str) -> dict[str, str]:
    """`{publicKey, privateKey, subject}` from Secrets Manager."""
    raw = secrets_client.get_secret_value(SecretId=secret_id)["SecretString"]
    data = json.loads(raw)
    return {k: str(data[k]) for k in ("publicKey", "privateKey", "subject")}
