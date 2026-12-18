"""Clock-alert Lambda: wired from env, skips a Listing that does not exist."""

from annasetu.adapters import wiring
from annasetu.handlers.scheduler import clock_alert


def test_handler_skips_unknown_listing(monkeypatch, core_table, audit_table):
    wiring.client.cache_clear()
    for name, value in {
        "CORE_TABLE": core_table,
        "AUDIT_TABLE": audit_table,
        "EVENT_BUS_NAME": "bus",
        "EVENT_DLQ_URL": "https://sqs/dlq",
    }.items():
        monkeypatch.setenv(name, value)
    event = {"listingId": "L404", "kind": "CLOCK_15", "safeUntil": "2026-12-19T16:30:00.000Z"}
    assert clock_alert.handler(event, None) == {"outcome": "SKIPPED_INACTIVE"}
    wiring.client.cache_clear()
