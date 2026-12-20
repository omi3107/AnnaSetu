import pytest

from annasetu.adapters import wiring


@pytest.fixture(autouse=True)
def fresh_clients():
    wiring.client.cache_clear()
    yield
    wiring.client.cache_clear()


def test_unit_of_work_from_env(monkeypatch):
    for name, value in {
        "CORE_TABLE": "core",
        "AUDIT_TABLE": "audit",
        "EVENT_BUS_NAME": "annasetu-domain-dev",
        "EVENT_DLQ_URL": "https://sqs/dlq",
    }.items():
        monkeypatch.setenv(name, value)
    assert wiring.unit_of_work() is not None
    assert wiring.client("dynamodb") is wiring.client("dynamodb")


def test_missing_env_is_a_clear_error(monkeypatch):
    monkeypatch.delenv("CORE_TABLE", raising=False)
    with pytest.raises(RuntimeError, match="CORE_TABLE"):
        wiring.idempotency_store()


def test_food_safety_adapters_from_env(monkeypatch):
    for name, value in {
        "CORE_TABLE": "core",
        "CLOCK_SCHEDULE_GROUP": "annasetu-clock-dev",
        "CLOCK_ALERT_TARGET_ARN": "arn:aws:lambda:ap-south-1:1:function:f",
        "CLOCK_SCHEDULER_ROLE_ARN": "arn:aws:iam::1:role/r",
    }.items():
        monkeypatch.setenv(name, value)
    assert wiring.listing_store() is not None
    assert wiring.clock_scheduler() is not None
    assert wiring.safety_rules().version == "safety_rules_v1"


def test_presigned_links_use_the_regional_s3_address(monkeypatch):
    # Global s3.amazonaws.com 307-redirects for new buckets; browsers fail CORS on that.
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "x")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "y")
    from annasetu.adapters.media import MediaStore
    from annasetu.adapters.wiring import s3_client

    url = MediaStore(s3_client("ap-south-1"), bucket="media-b").presign_put("k.jpg", "image/jpeg")
    assert url.startswith("https://media-b.s3.ap-south-1.amazonaws.com/k.jpg?")
    assert "X-Amz-Algorithm=AWS4-HMAC-SHA256" in url
