"""Adapter vs engine: the Format layer must not change a single bit."""
import random
from fractions import Fraction

import modules  # noqa: F401
from core import get
from modules.numeric.engine import v14 as engine
from modules.numeric.a21h import sort_key

RNG = random.Random(5)


def test_encode_matches_the_engine():
    fmt = get("a21h14")
    for _ in range(3000):
        num = RNG.randrange(-10**9, 10**9)
        den = RNG.randrange(1, 10**9)
        x = Fraction(num, den) * Fraction(2) ** RNG.randrange(-30, 30)
        assert fmt.encode(x) == engine.A21H14.encode_frac(x)


def test_decode_matches_the_engine():
    fmt = get("a21h14")
    for _ in range(3000):
        code = RNG.randrange(0, 1 << 32)
        expected = engine.A21H14.decode_frac(code)
        got = fmt.decode(code)
        if isinstance(expected, float):                 # nan / inf
            assert got in ("nan", "inf", "-inf")
        else:
            assert got == expected


def test_dyadic_reconstructs_the_value():
    fmt = get("a21h14")
    for _ in range(3000):
        code = RNG.randrange(0, 1 << 32)
        d = fmt.dyadic(code)
        value = fmt.decode(code)
        if d is None:
            assert isinstance(value, str)
            continue
        sign, p, k = d
        assert Fraction(sign * p, 1 << k) == value


def test_sort_key_matches_the_engine():
    for _ in range(3000):
        code = RNG.randrange(0, 1 << 32)
        assert sort_key(code) == engine.sort_key(code)
