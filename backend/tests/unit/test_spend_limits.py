from datetime import UTC, datetime

import pytest

from annasetu.config.loader import VersionedConfig, load_config
from annasetu.domain.spend import SpendLimits

DATA = VersionedConfig("t", "t1", {"daily": {"polly": 3}, "perUserDaily": {"voice_turns": 2}})


def test_shipped_config_loads_with_a_cap_for_every_paid_meter():
    limits = SpendLimits.from_config(load_config("spend_limits_v1"))
    for meter in ("bedrock_main", "bedrock_fallback", "transcribe", "polly", "routes", "places"):
        assert limits.cap(meter) > 0
    assert limits.cap("voice_turns", user="u1") > 0


def test_unknown_meter_is_refused():
    assert SpendLimits.from_config(DATA).cap("new_paid_thing") == 0


def test_day_is_the_ist_date():
    limits = SpendLimits.from_config(DATA)
    # 19:00 UTC = 00:30 IST next day
    assert limits.day(datetime(2026, 12, 19, 19, 0, tzinfo=UTC)) == "2026-12-20"


def test_keys_split_global_and_per_user():
    limits = SpendLimits.from_config(DATA)
    now = datetime(2026, 12, 19, 6, 0, tzinfo=UTC)
    assert limits.key("polly", now) == "SPEND#polly#2026-12-19"
    assert limits.key("voice_turns", now, user="u1") == "SPEND#USER#u1#voice_turns#2026-12-19"


def test_negative_cap_rejected():
    with pytest.raises(ValueError):
        SpendLimits.from_config(VersionedConfig("t", "x", {"daily": {"polly": -1}}))
