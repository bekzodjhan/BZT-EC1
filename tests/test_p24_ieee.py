"""P24 is IEEE binary32 and must be bit-identical to the hardware, not merely similar.

The brief says a format that is IEEE float32 under the hood must not be sold as a new format, so
the claim "P24 == binary32" needs a test against the machine, not against another Python routine.
`struct.pack("<f", x)` is the hardware's own round-half-to-even conversion, which makes it an
independent oracle for both directions.
"""
from __future__ import annotations

import math
import random
import struct

import pytest

import modules  # noqa: F401
from core import get


def _bits(x: float) -> int:
    return struct.unpack("<I", struct.pack("<f", x))[0]


def _value(b: int) -> float:
    return struct.unpack("<f", struct.pack("<I", b))[0]


@pytest.fixture(scope="module")
def p24():
    return get("p24")


def test_random_doubles_encode_like_the_hardware(p24):
    rng = random.Random(754)
    for _ in range(20_000):
        x = rng.choice((-1.0, 1.0)) * math.exp(rng.uniform(-80, 80))
        assert struct.unpack("<f", struct.pack("<f", x))[0] == _value(_bits(x))
        assert p24.encode(x) == _bits(x), x


def test_round_trip_matches_binary32_bit_for_bit(p24):
    """Every finite code round-trips; NaN payloads collapse to the canonical NaN."""
    rng = random.Random(755)
    for _ in range(20_000):
        code = rng.getrandbits(32)
        x = _value(code)
        if math.isnan(x):
            assert p24.encode(x) == 0x7FC00000
        else:
            assert p24.encode(x) == code, hex(code)


@pytest.mark.parametrize("x", [
    0.0, -0.0, 1.0, -1.0, 0.1, 1e-45, 5.877471754111438e-39, 1.1754943508222875e-38,
    3.4028234663852886e38, float("inf"), float("-inf"),
])
def test_specials_and_boundaries(p24, x):
    assert p24.encode(x) == _bits(x)


def test_nan_is_canonical(p24):
    assert p24.encode(float("nan")) == 0x7FC00000
    assert p24.encode(-float("nan")) == 0x7FC00000


def test_overflow_goes_to_infinity(p24):
    assert p24.encode(1e300) == _bits(float("inf"))
    assert p24.decode(p24.encode(-1e300)) == "-inf"


def test_subnormal_range_is_the_hardware_range(p24):
    smallest = 2.0 ** -149
    assert p24.decode(p24.encode(smallest)) == struct.unpack("<f", struct.pack("<f", smallest))[0]
    assert p24.decode(p24.encode(smallest / 2)) == 0.0
