"""C path vs Python reference: bit-for-bit, or the library is not used.

The suite skips without the shared library, which is right for a laptop and wrong for CI — a skip
looks green, so a build step that quietly stopped producing `libbzt.so` would hide the loss of the
C path (finding F-A15). CI therefore sets `BZT_REQUIRE_NATIVE=1`, and this module then fails.
"""
import os
import random

import pytest

import modules  # noqa: F401
from core import get

_native = pytest.importorskip("formats._native")

if not _native.available():
    message = "csrc/libbzt.so is not built (make -C csrc libbzt.so)"
    if os.environ.get("BZT_REQUIRE_NATIVE"):
        raise RuntimeError(f"BZT_REQUIRE_NATIVE is set but {message}")
    pytest.skip(message, allow_module_level=True)

A21H = get("a21h14")
RNG = random.Random(2718)


def test_encode_matches_python():
    for _ in range(20000):
        x = RNG.uniform(-300, 300) * (10.0 ** RNG.randrange(-10, 10))
        assert A21H.encode(x) == _native.encode(x), x


def test_decode_matches_python():
    for _ in range(20000):
        code = RNG.randrange(0, 1 << 32)
        py = A21H.to_float(code)
        c = _native.decode(code)
        assert (py != py and c != c) or py == c, hex(code)


def test_special_values_agree():
    for x in (0.0, -0.0, float("inf"), float("-inf"), float("nan")):
        assert A21H.encode(x) == _native.encode(x)


def test_boundary_codes_agree():
    for code in (0, 1, 0x1FFFFFFF, 0x20000000, 0x3FE00000, 0x7FFFFFFF, 0x80000000,
                 0xBFE00000, 0xFFFFFFFF):
        py, c = A21H.to_float(code), _native.decode(code)
        assert (py != py and c != c) or py == c


def test_encode_matches_python_in_the_wrap_band():
    """F-S8: when the fraction rounds up past 1, the uniform candidate wraps into the next
    integer. That band is 2^-23 wide, so 20k random values never land in it; the fractions below
    are built to sit there and to be unreachable for the hull grid, which is the only case where
    the wrap's error bookkeeping changes the choice (before the fix the C encoder answered 2.0
    for 1.99999999999997 — 2000x worse than the hull code it should have picked).
    """
    values = []
    for base in (1.0, 2.0, 5.0, 63.0, 127.0):
        for j in range(25, 46):
            for m in (1, 3, 5, 7, 9):
                fp = 1.0 - 2.0 ** -24 - m * 2.0 ** -j
                if 0.0 < fp < 1.0:
                    values.append(base + fp)
    assert len(values) > 500
    for x in values:
        assert A21H.encode(x) == _native.encode(x), x


def test_wrap_band_choice_is_the_more_accurate_one():
    """The chosen code must be at least as accurate as the plain uniform grid would be."""
    for base in (1.0, 2.0, 63.0):
        for j in range(25, 46):
            for m in (1, 5, 9):
                fp = 1.0 - 2.0 ** -24 - m * 2.0 ** -j
                if not 0.0 < fp < 1.0:
                    continue
                x = base + fp
                code = A21H.encode(x)
                chosen = abs(float(A21H.engine.decode_frac(code)) - x)
                assert chosen <= 1.0 - fp, (x, hex(code), chosen)


def test_encode_matches_python_at_ring_grid_midpoints():
    """Exact ties: the midpoint between two adjacent ring codes is equidistant from both, so the
    canonical choice is decided by payload parity. Random values never test this (a midpoint is
    measure zero) and the fast path used to ignore parity entirely (F-S9)."""
    engine = A21H.engine
    hull = engine.hull
    values = []
    for r in range(1, (1 << hull.F) - 1, 997):
        u = (hull.u_of_r(r) + hull.u_of_r(r + 1)) / 2
        if 0 <= u < 1:
            values.append(1.0 + float(u))          # the midpoint is dyadic, so this is exact
    assert len(values) > 500
    for x in values:
        assert A21H.encode(x) == _native.encode(x), x
