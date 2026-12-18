"""ULID ids: 26 chars, Crockford base32, sortable by creation time (data-model §1)."""

import os
import time

_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


def new_ulid(*, now_ms: int | None = None, randomness: bytes | None = None) -> str:
    """48-bit millisecond timestamp + 80 random bits."""
    ms = int(time.time() * 1000) if now_ms is None else now_ms
    rand = os.urandom(10) if randomness is None else randomness
    if not 0 <= ms < 2**48 or len(rand) != 10:
        raise ValueError("ULID needs a 48-bit timestamp and 10 random bytes")
    value = (ms << 80) | int.from_bytes(rand, "big")
    return "".join(_ALPHABET[(value >> shift) & 31] for shift in range(125, -1, -5))
