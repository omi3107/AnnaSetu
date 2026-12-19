from datetime import UTC, datetime, timedelta

import pytest

from annasetu.adapters.spend_guard import (
    DynamoSpendMeter,
    GuardedModel,
    GuardedPlaces,
    GuardedTravel,
    GuardedVoice,
    MemorySpendMeter,
)
from annasetu.config.loader import VersionedConfig
from annasetu.domain.spend import SpendLimitReached, SpendLimits

LIMITS = SpendLimits.from_config(
    VersionedConfig(
        "t",
        "t1",
        {
            "daily": {
                "bedrock_main": 2,
                "bedrock_fallback": 1,
                "polly": 1,
                "routes_matrix": 3,
                "routes": 1,
                "places": 1,
            },
            "perUserDaily": {"voice_turns": 2},
        },
    )
)


class Clock:
    def __init__(self):
        self.t = datetime(2026, 12, 19, 6, 0, tzinfo=UTC)

    def __call__(self):
        return self.t


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def meter(ddb, core_table, clock):
    return DynamoSpendMeter(ddb, table=core_table, limits=LIMITS, now=clock)


def test_dynamo_meter_refuses_past_cap_and_resets_next_ist_day(meter, clock):
    meter.take("bedrock_main")
    meter.take("bedrock_main")
    with pytest.raises(SpendLimitReached):
        meter.take("bedrock_main")
    clock.t += timedelta(days=1)
    meter.take("bedrock_main")


def test_dynamo_meter_counts_units_and_per_user(meter):
    meter.take("routes_matrix", 3)
    with pytest.raises(SpendLimitReached):
        meter.take("routes_matrix", 1)
    meter.take("voice_turns", user="u1")
    meter.take("voice_turns", user="u1")
    with pytest.raises(SpendLimitReached) as e:
        meter.take("voice_turns", user="u1")
    assert e.value.scope == "user"
    meter.take("voice_turns", user="u2")  # other users keep their own budget


def test_dynamo_meter_sets_ttl(meter, ddb, core_table):
    meter.take("polly")
    item = ddb.get_item(
        TableName=core_table, Key={"pk": {"S": "SPEND#polly#2026-12-19"}, "sk": {"S": "COUNT"}}
    )["Item"]
    assert item["used"]["N"] == "1" and int(item["ttl"]["N"]) > 0


def test_unknown_meter_never_runs(meter):
    with pytest.raises(SpendLimitReached):
        meter.take("something_new")


class Spy:
    def __init__(self):
        self.calls = 0

    def complete(self, *a):
        self.calls += 1
        return "ok"

    def ask(self, *a):
        self.calls += 1
        return "q"

    def speak(self, *a):
        self.calls += 1
        return b"mp3"

    def legs(self, *a, **k):
        self.calls += 1
        return "real"

    def route(self, *a, **k):
        self.calls += 1
        return [[1, 2]]

    def search(self, *a, **k):
        self.calls += 1
        return [{"label": "x"}]

    reverse = search


def test_model_fallback_has_its_own_cap(clock):
    m, spy = MemorySpendMeter(LIMITS, clock), Spy()
    g = GuardedModel(spy, m, fallback_model="opus")
    g.complete("haiku", "s", "t", [], 10)
    g.complete("opus", "s", "t", [], 10)
    with pytest.raises(SpendLimitReached):
        g.ask("opus", "s", "t", 10)
    g.ask("haiku", "s", "t", 10)
    with pytest.raises(SpendLimitReached):
        g.complete("haiku", "s", "t", [], 10)
    assert spy.calls == 3


def test_voice_refuses_without_calling_polly(clock):
    m, spy = MemorySpendMeter(LIMITS, clock), Spy()
    g = GuardedVoice(spy, m)
    g.speak("a", {})
    with pytest.raises(SpendLimitReached):
        g.speak("b", {})
    assert spy.calls == 1


def test_travel_and_places_fall_back_free(clock):
    m, real, free = MemorySpendMeter(LIMITS, clock), Spy(), Spy()
    t = GuardedTravel(real, free, m)
    t.legs("L", (0, 0), {"a": 1, "b": 2})
    t.legs("L", (0, 0), {"a": 1, "b": 2})  # 2 + 2 elements > cap 3 → free estimate
    assert (real.calls, free.calls) == (1, 1)
    assert t.route((0, 0), (1, 1)) == [[1, 2]]
    assert t.route((0, 0), (1, 1)) is None
    p = GuardedPlaces(Spy(), m)
    assert p.search("x") and p.reverse(1, 2) == []
