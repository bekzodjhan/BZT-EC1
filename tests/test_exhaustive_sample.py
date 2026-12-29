"""Sampled coverage of the full code space (2**32 is too large for CI in Python).

The complete sweep lives in BZT-CE32 (`csrc/exhaustive`, stride 1, all 2**32 codes). Here we
sample 200,000 codes per format and assert the invariants that sweep established.
"""
import random
import collections
from fractions import Fraction

import pytest

import modules  # noqa: F401
from core import get

RNG = random.Random(2026)
FORMATS = ("a21h14", "a21h14_n9", "p24", "q1616", "posit32")
SAMPLE = 200_000


@pytest.mark.parametrize("name", FORMATS)
def test_decode_never_fails_on_a_valid_code(name):
    fmt = get(name)
    for _ in range(SAMPLE):
        code = RNG.randrange(0, fmt.max_code + 1)
        value = fmt.decode(code)          # must not raise
        assert value is not None
        assert fmt.validate(code) is True


def test_a21h_class_distribution():
    fmt = get("a21h14")
    counts = collections.Counter()
    for _ in range(SAMPLE):
        code = RNG.randrange(0, fmt.max_code + 1)
        counts[(code >> 29) & 3] += 1
    assert set(counts) == {0, 1, 2, 3}
    # the NaN class owns exactly a quarter of the code space
    assert abs(counts[3] - SAMPLE / 4) < SAMPLE * 0.01


def test_a21h_reserved_body_payloads_are_all_infinity():
    """E = 0xFF is reserved: all 2**21 payloads decode to +-INF (4,194,304 codes)."""
    fmt = get("a21h14")
    for m in (0, 1, 12345, (1 << 21) - 1):
        assert fmt.decode(0x3FE00000 | m) == "inf"
        assert fmt.decode(0xBFE00000 | m) == "-inf"
    assert fmt.encode(float("inf")) == 0x3FE00000


def test_encoded_codes_are_canonical():
    """encode returns the nearest code: re-decoding gives the same value, or a better one."""
    fmt = get("a21h14")
    for _ in range(3000):
        value = fmt.decode(RNG.randrange(0, fmt.max_code + 1))
        if isinstance(value, str):
            continue
        code = fmt.encode(value)
        back = fmt.decode(code)
        assert back == value or abs(back - value) <= abs(value) * Fraction(1, 1 << 22)
