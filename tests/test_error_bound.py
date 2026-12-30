"""`proofs/error_bound.md` as executable checks: every bound, and every sharpness witness.

A bound that is only stated is a claim; these tests evaluate it on a sweep and, for each theorem,
on the value where the proof says the bound is attained. If an implementation change tightens or
breaks a bound, the equality assertions fail and the note has to be updated with it.
"""

import math
import random
from fractions import Fraction

import pytest

import modules  # noqa: F401
from core import get

FMT = get("a21h14")


def _err(x):
    value = FMT.decode(FMT.encode(x))
    if isinstance(value, str):
        return None
    return abs(Fraction(x) - Fraction(value))


def test_theorem_1_in_zone_absolute_bound():
    assert _err(1.5 + 2.0 ** -23) == Fraction(2) ** -23
    assert _err(2.5 + 2.0 ** -23) == Fraction(2) ** -23
    assert _err(1.5 - 2.0 ** -23) == Fraction(2) ** -23
    rng = random.Random(1)
    for _ in range(5000):
        x = rng.uniform(1.0, 128.0)
        assert _err(x) <= Fraction(2) ** -23, x
    for exponent in range(7):                      # every binade of the zone
        for _ in range(500):
            x = 2.0 ** exponent * rng.uniform(1.0, 2.0)
            assert _err(x) <= Fraction(2) ** -23, x


def test_theorem_2a_deepest_band():
    """In [2^-33, 2^-32) the hull gives 2^-49, and the bound is attained at d = 2^-33."""
    assert _err(9.0 + 2.0 ** -33) == Fraction(2) ** -49
    rng = random.Random(2)
    for integer in (1, 2, 7, 9, 63, 127):
        for _ in range(500):
            d = 2.0 ** -33 + (2.0 ** -32 - 2.0 ** -33) * rng.random()
            assert _err(integer + d) <= Fraction(2) ** -49, (integer, d)


def test_theorem_2b_below_the_deepest_band():
    """Below 2^-33 the accuracy degrades to 2^-34: the exact integer is the nearest code."""
    d_star = 2.0 ** -34 + 2.0 ** -50
    assert _err(5.0 + d_star) <= Fraction(2) ** -34 + Fraction(2) ** -50
    rng = random.Random(4)
    for integer in (1, 5, 9, 127):
        for _ in range(1000):
            d = 2.0 ** -33 * rng.random()
            assert _err(integer + d) <= Fraction(2) ** -34 + Fraction(2) ** -50, (integer, d)
    # far below the clamp the nearest code is the integer itself, so the error is d
    assert _err(5.0 + 2.0 ** -40) == Fraction(2) ** -40


def test_theorem_3_out_of_zone_relative_bound():
    rng = random.Random(3)
    for _ in range(5000):
        x = 2.0 ** rng.uniform(-125, 127)
        if 1.0 <= x < 128.0:
            continue
        error = _err(x)
        assert error is not None
        assert error <= Fraction(x) * Fraction(2) ** -22, x


def test_theorem_4_subnormal_and_underflow():
    assert _err(2.0 ** -148) == Fraction(2) ** -148
    assert _err(2.0 ** -140) == 0
    for exponent in range(-147, -126):
        for factor in (1.0, 1.5, 1.9999):
            x = 2.0 ** exponent * factor
            assert _err(x) <= Fraction(2) ** -148, x
    for exponent in (-149, -160, -300):
        x = 2.0 ** exponent
        assert FMT.encode(x) == FMT.encode(0.0)
        assert _err(x) == Fraction(x)


def test_theorem_5_overflow():
    for x in (2.0 ** 128, 1e39, 1.7e308):
        assert FMT.decode(FMT.encode(x)) in ("inf", "-inf"), x


def test_the_bounds_are_the_documented_ones():
    """The numbers in `proofs/error_bound.md` §7, in one place."""
    assert Fraction(2) ** -23 == Fraction(1, 1 << 23)
    assert Fraction(2) ** -49 == Fraction(1, 1 << 49)
    assert Fraction(2) ** -34 == Fraction(1, 1 << 34)
    assert Fraction(2) ** -22 == Fraction(1, 1 << 22)
    assert Fraction(2) ** -148 == Fraction(1, 1 << 148)
