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
