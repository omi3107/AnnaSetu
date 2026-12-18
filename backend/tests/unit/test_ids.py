import re

from annasetu.domain.ids import new_ulid

CROCKFORD = re.compile(r"[0-9A-HJKMNP-TV-Z]{26}")


def test_ulid_is_26_crockford_chars():
    assert CROCKFORD.fullmatch(new_ulid())


def test_ulid_starts_with_time_so_ids_sort_by_creation():
    earlier = new_ulid(now_ms=1_700_000_000_000, randomness=b"\xff" * 10)
    later = new_ulid(now_ms=1_700_000_000_001, randomness=b"\x00" * 10)
    assert earlier < later


def test_ulid_is_deterministic_for_given_inputs():
    assert new_ulid(now_ms=0, randomness=b"\x00" * 10) == "0" * 26
    assert new_ulid(now_ms=1, randomness=b"\x00" * 10) == "0" * 9 + "1" + "0" * 16
