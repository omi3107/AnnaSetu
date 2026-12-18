"""Publisher retries, dead-letters, and never raises (ticket 04)."""

import json

import pytest
from botocore.exceptions import ClientError

from annasetu.adapters.event_publisher import EventBridgePublisher
from annasetu.domain.audit import SYSTEM_ACTOR
from annasetu.domain.events import DomainEvent


def event(n=0):
    return DomainEvent.create(
        type="ClockAlert", listing_id=f"L{n}", entity_id=None, actor=SYSTEM_ACTOR
    )


class FlakyEvents:
    """Wraps the moto client: fails the first `failures` calls, then delegates."""

    def __init__(self, real, failures=0, reject_first_entry_once=False):
        self.real, self.failures, self.reject = real, failures, reject_first_entry_once
        self.calls = 0

    def put_events(self, Entries):  # noqa: N803 - boto3 signature
        self.calls += 1
        if self.calls <= self.failures:
            raise ClientError({"Error": {"Code": "ThrottlingException"}}, "PutEvents")
        if self.reject:
            self.reject = False
            out = self.real.put_events(Entries=Entries[1:])
            failed = {"ErrorCode": "InternalFailure", "ErrorMessage": "try again"}
            return {"FailedEntryCount": 1, "Entries": [failed, *out["Entries"]]}
        return self.real.put_events(Entries=Entries)


def make(events_client, sqs_client, bus, dlq, **kw):
    delays = []
    pub = EventBridgePublisher(
        events_client, sqs_client, bus_name=bus, dead_letter_url=dlq, sleep=delays.append, **kw
    )
    return pub, delays


def test_retries_throttling_then_publishes(
    events_client, sqs_client, domain_bus, dead_letter_url, drain
):
    flaky = FlakyEvents(events_client, failures=2)
    pub, delays = make(flaky, sqs_client, domain_bus["name"], dead_letter_url)
    e = event()

    result = pub.publish([e])

    assert result.published == [e.event_id] and not result.dead_lettered
    assert flaky.calls == 3
    assert delays == [0.1, 0.2]  # exponential backoff
    assert len(drain(domain_bus["capture_url"])) == 1


def test_retries_only_the_failed_entries(
    events_client, sqs_client, domain_bus, dead_letter_url, drain
):
    flaky = FlakyEvents(events_client, reject_first_entry_once=True)
    pub, _ = make(flaky, sqs_client, domain_bus["name"], dead_letter_url)
    a, b = event(1), event(2)

    result = pub.publish([a, b])

    assert sorted(result.published) == sorted([a.event_id, b.event_id])
    ids = [m["detail"]["eventId"] for m in drain(domain_bus["capture_url"])]
    assert sorted(ids) == sorted([a.event_id, b.event_id])  # no duplicates


def test_gives_up_after_max_attempts_and_dead_letters(
    events_client, sqs_client, domain_bus, dead_letter_url, drain
):
    flaky = FlakyEvents(events_client, failures=99)
    pub, _ = make(flaky, sqs_client, domain_bus["name"], dead_letter_url, max_attempts=3)
    e = event()

    result = pub.publish([e])

    assert flaky.calls == 3
    assert result.dead_lettered == [e.event_id]
    (dead,) = drain(dead_letter_url)
    assert dead["reason"] == "PUBLISH_FAILED" and "Throttling" in dead["error"]
    assert dead["entry"]["DetailType"] == "ClockAlert"
    assert json.loads(dead["entry"]["Detail"])["eventId"] == e.event_id


def test_batches_of_ten(events_client, sqs_client, domain_bus, dead_letter_url, drain):
    pub, _ = make(events_client, sqs_client, domain_bus["name"], dead_letter_url)
    result = pub.publish([event(n) for n in range(23)])
    assert len(result.published) == 23


def test_dead_letter_failure_is_logged_not_raised(
    events_client, sqs_client, dead_letter_url, caplog
):
    flaky = FlakyEvents(events_client, failures=99)
    pub, _ = make(flaky, sqs_client, "bus", "https://sqs.ap-south-1.amazonaws.com/1/missing")
    e = event()

    result = pub.publish([e])

    assert result.lost == [e.event_id]
    assert "could not be dead-lettered" in caplog.text


@pytest.mark.parametrize("attempts", [1, 2])
def test_attempts_are_configurable(events_client, sqs_client, dead_letter_url, attempts):
    flaky = FlakyEvents(events_client, failures=99)
    pub, _ = make(flaky, sqs_client, "bus", dead_letter_url, max_attempts=attempts)
    pub.publish([event()])
    assert flaky.calls == attempts
