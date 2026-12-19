"""Web Push (notifications 04: criteria 1, 8, 9; D27, D90). Fake push endpoint."""

import json

import boto3
import pytest
from test_notifier import NOW, OFFER, SENSITIVE_ADDRESS, event
from test_notifier import w as w  # noqa: F401 - fixture

from annasetu.adapters.web_push import vapid_from_secret
from annasetu.config.loader import load_config
from annasetu.domain.notification_templates import Templates
from annasetu.services import notifications as svc
from annasetu.services.errors import ServiceError
from annasetu.services.notification_channels import PushChannel

TEMPLATES = Templates.from_config(load_config("notification_templates_v1"))


class FakePushService:
    """Answers per endpoint; records payloads."""

    def __init__(self):
        self.status: dict[str, int] = {}
        self.sent: list[tuple[str, dict]] = []

    def send(self, subscription, payload):
        status = self.status.get(subscription["endpoint"], 201)
        self.sent.append((subscription["endpoint"], json.loads(payload)))
        return status


def subscribe(store, user, device):
    return svc.register_push(
        store,
        user_id=user,
        body={"endpoint": f"https://push.test/{device}", "keys": {"p256dh": "k", "auth": "a"}},
        user_agent="Chrome Android",
        now=NOW,
    )["subscriptionId"]


@pytest.fixture
def push(w):  # noqa: F811
    service = FakePushService()
    ports = w.ports(channels=False)
    ports.channels = {"push": PushChannel(service, w.store, TEMPLATES)}
    return service, ports


def test_criterion_1_action_needed_alert_is_pushed_with_minimal_payload(w, push):  # noqa: F811
    service, ports = push
    subscribe(w.store, "si", "phone")
    svc.notify(ports, event("ShareOffered", "SH1", OFFER), now=NOW)
    [(endpoint, payload)] = service.sent
    assert endpoint == "https://push.test/phone"
    assert set(payload) == {"type", "title", "body", "link", "notificationId"}
    assert payload["type"] == "OFFER_NEW" and payload["title"] == "New Offer: 40 Plates"
    assert payload["link"] == "/offers?role=SITE_INCHARGE:S1"
    assert SENSITIVE_ADDRESS not in json.dumps(payload)


def test_info_rows_are_not_pushed(w, push):  # noqa: F811
    service, ports = push
    subscribe(w.store, "si", "phone")
    svc.notify(ports, event("ShareRejected", "SH1", OFFER), now=NOW)
    assert service.sent == []


def test_criterion_8_gone_endpoint_is_deleted_and_other_devices_still_get_push(w, push):  # noqa: F811
    service, ports = push
    subscribe(w.store, "si", "old-phone")
    subscribe(w.store, "si", "new-phone")
    service.status["https://push.test/old-phone"] = 410
    svc.notify(ports, event("ShareOffered", "SH1", OFFER), now=NOW)
    assert {e for e, _ in service.sent} == {
        "https://push.test/old-phone",
        "https://push.test/new-phone",
    }
    left = [s["endpoint"] for s in w.store.push_subscriptions("si")]
    assert left == ["https://push.test/new-phone"]
    [item] = w.inbox("si", "SITE_INCHARGE", "S1")["items"]
    assert w.store.notification("si", item["notificationId"])["channelsSent"]["push"] is True


def test_push_off_sends_none_but_in_app_works(w, push):  # noqa: F811
    service, ports = push
    subscribe(w.store, "si", "phone")
    w.users["si"]["notificationPrefs"] = {"email": True, "push": False}
    assert svc.notify(ports, event("ShareOffered", "SH1", OFFER), now=NOW).created == 1
    assert service.sent == []


def test_criterion_9_sign_out_deletes_this_device_only(w):  # noqa: F811
    phone = subscribe(w.store, "si", "phone")
    subscribe(w.store, "si", "laptop")
    assert subscribe(w.store, "si", "phone") == phone  # same device: no duplicate
    svc.delete_push(w.store, user_id="si", subscription_id=phone)
    assert [s["endpoint"] for s in w.store.push_subscriptions("si")] == ["https://push.test/laptop"]
    svc.delete_push(w.store, user_id="donor", subscription_id="laptop-id")  # not theirs: no-op
    assert len(w.store.push_subscriptions("si")) == 1


@pytest.mark.parametrize(
    "body",
    [
        {"endpoint": "http://insecure", "keys": {"p256dh": "k", "auth": "a"}},
        {"endpoint": "https://push.test/x", "keys": {"p256dh": "k"}},
        {"endpoint": "https://push.test/x"},
    ],
)
def test_invalid_subscriptions_are_rejected(w, body):  # noqa: F811
    with pytest.raises(ServiceError) as e:
        svc.register_push(w.store, user_id="si", body=body, user_agent=None, now=NOW)
    assert e.value.status == 400


def test_rest_push_subscription_routes_need_no_active_role(w, rest_env, api_event):  # noqa: F811
    from annasetu.handlers.rest import notifications as api

    body = {"endpoint": "https://push.test/p", "keys": {"p256dh": "k", "auth": "a"}}
    ev = api_event("POST", sub="si", body=body, headers={"User-Agent": "Firefox"})
    ev["resource"] = "/me/push-subscriptions"
    res = api.handler(ev, None)
    assert res["statusCode"] == 201
    sid = json.loads(res["body"])["subscriptionId"]
    ev = api_event("DELETE", sub="si", path_params={"id": sid})
    ev["resource"] = "/me/push-subscriptions/{id}"
    assert api.handler(ev, None)["statusCode"] == 204
    assert w.store.push_subscriptions("si") == []


def test_vapid_keys_come_from_secrets_manager(aws):
    sm = boto3.client("secretsmanager", region_name=aws)
    value = {"publicKey": "pub", "privateKey": "priv", "subject": "mailto:team@annasetu.test"}
    arn = sm.create_secret(Name="vapid", SecretString=json.dumps(value))["ARN"]
    assert vapid_from_secret(sm, arn) == value


def test_push_is_off_without_pywebpush_or_keys(monkeypatch):
    import importlib.util

    from annasetu.adapters import wiring

    monkeypatch.setenv("VAPID_SECRET_ARN", "arn:aws:secretsmanager:ap-south-1:1:secret:vapid")
    real = importlib.util.find_spec
    monkeypatch.setattr(
        importlib.util, "find_spec", lambda n, *a: None if n == "pywebpush" else real(n, *a)
    )
    wiring._push_channel.cache_clear()
    assert wiring._push_channel() is None
    wiring._push_channel.cache_clear()
